"""PostgreSQL descartável, PDFs em memória e Storage HTTP isolado para os testes."""

import json
import os
import subprocess
import sys
import threading
from io import BytesIO
from pathlib import Path
from secrets import token_urlsafe
from types import SimpleNamespace
from urllib.parse import parse_qs, quote, unquote, urlsplit
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from fastapi.testclient import TestClient
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pydantic import SecretStr
from pypdf import PdfWriter
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from main import app
from models.usuario import Usuario
from services.auth import emitir_token


@pytest.fixture(scope="session")
def banco_pg():
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Requer o Postgres descartável de scripts/relatorios/compose.yml")
    url = urlsplit(dsn)
    if (
        url.scheme != "postgresql"
        or url.hostname not in ("127.0.0.1", "localhost")
        or url.port != 15435
        or url.path != "/c317_relatorios_test"
    ):
        pytest.fail("TEST_DATABASE_URL deve apontar somente ao banco local descartável de relatórios")
    # O banco da URL só fornece a conexão administrativa. Nunca recebe migrações
    # ou TRUNCATE: todos os dados ficam em outro banco criado por esta sessão.
    database_name = "c317_api_test_" + uuid4().hex
    test_dsn = url._replace(path="/" + database_name).geturl()
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(database_name)))
        try:
            result = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=Path(__file__).resolve().parents[1],
                env={**os.environ, "DATABASE_URL": test_dsn, "JWT_SECRET": ""},
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0, result.stderr
            yield test_dsn
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(database_name)))


@pytest.fixture
def engine_pg(banco_pg):
    # Só limpa o banco novo criado por esta sessão, depois de aplicar as migrações.
    with psycopg.connect(banco_pg) as db:
        db.execute("""TRUNCATE app.auditoria, app.relatorio, app.upload, app.execucao_pipeline,
            app.login_limits, app.usuario, serving.relatorio, serving.serie, serving.resumo_card,
            serving.indicador, serving.versao RESTART IDENTITY CASCADE""")
    engine = create_engine(banco_pg.replace("postgresql://", "postgresql+psycopg://", 1))
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def api_pg(banco_pg, engine_pg, monkeypatch, storage_local):
    monkeypatch.setattr(settings, "jwt_secret", SecretStr(token_urlsafe(48)))
    with Session(engine_pg) as db:
        usuario = Usuario(
            nome="Gestor de teste",
            email="gestor@example.org",
            senha_hash="hash-nao-utilizado-neste-teste",
            papel="editor",
            ativo=True,
        )
        db.add(usuario)
        db.commit()
        headers = {"Authorization": "Bearer " + emitir_token(usuario).access_token}

    def get_test_db():
        with Session(engine_pg) as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    try:
        with TestClient(app) as client:
            yield client, banco_pg, headers, storage_local
    finally:
        app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def pdf_valido():
    arquivo = BytesIO()
    escritor = PdfWriter()
    escritor.add_blank_page(width=72, height=72)
    escritor.write(arquivo)
    return arquivo.getvalue()


@pytest.fixture
def storage_local(monkeypatch):
    estado = SimpleNamespace(objetos={}, chamadas=[], falhar_envio=False)
    chave = "chave-exclusiva-do-storage-de-teste"

    class Handler(BaseHTTPRequestHandler):
        def _responder(self, codigo, dados=b"", tipo="application/json"):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.end_headers()
            self.wfile.write(dados)

        def _autorizado(self):
            return (
                self.headers.get("Authorization") == f"Bearer {chave}"
                and self.headers.get("apikey") == chave
            )

        def do_POST(self):
            if not self._autorizado():
                return self._responder(403)
            corpo = self.rfile.read(int(self.headers["Content-Length"]))
            estado.chamadas.append(("POST", self.path, dict(self.headers), corpo))
            if self.path.startswith("/storage/v1/object/sign/c317/"):
                caminho = unquote(
                    self.path.removeprefix("/storage/v1/object/sign/c317/")
                )
                if caminho not in estado.objetos:
                    return self._responder(404)
                url = f"/object/sign/c317/{quote(caminho)}?token=assinatura-local"
                return self._responder(200, json.dumps({"signedURL": url}).encode())
            if estado.falhar_envio:
                return self._responder(503, chave.encode())
            caminho = unquote(self.path.removeprefix("/storage/v1/object/c317/"))
            if caminho in estado.objetos:
                return self._responder(409)
            if (
                self.headers.get("x-upsert") != "false"
                or self.headers.get("Content-Type")
                not in ("application/pdf", "text/csv; charset=utf-8")
            ):
                return self._responder(400)
            estado.objetos[caminho] = corpo
            self._responder(200, b"{}")

        def do_DELETE(self):
            if not self._autorizado():
                return self._responder(403)
            corpo = self.rfile.read(int(self.headers["Content-Length"]))
            estado.chamadas.append(("DELETE", self.path, dict(self.headers), corpo))
            if self.path != "/storage/v1/object/c317":
                return self._responder(404)
            for caminho in json.loads(corpo)["prefixes"]:
                estado.objetos.pop(caminho, None)
            self._responder(200, b"[]")

        def do_GET(self):
            url = urlsplit(self.path)
            if (
                not url.path.startswith("/storage/v1/object/sign/c317/")
                or parse_qs(url.query).get("token") != ["assinatura-local"]
            ):
                return self._responder(403)
            caminho = unquote(url.path.removeprefix("/storage/v1/object/sign/c317/"))
            if caminho not in estado.objetos:
                return self._responder(404)
            self._responder(200, estado.objetos[caminho], "application/pdf")

        def log_message(self, *args):
            pass

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(
        target=lambda: servidor.serve_forever(poll_interval=0.01), daemon=True
    )
    thread.start()
    estado.url = f"http://127.0.0.1:{servidor.server_port}"
    monkeypatch.setattr(settings, "supabase_url", estado.url)
    monkeypatch.setattr(settings, "supabase_service_role_key", chave)
    monkeypatch.setattr(settings, "supabase_storage_bucket", "c317")
    monkeypatch.setattr(settings, "storage_reports_prefix", "relatorios/")
    monkeypatch.setattr(settings, "storage_landing_prefix", "landing/")
    try:
        yield estado
    finally:
        servidor.shutdown()
        servidor.server_close()
        thread.join(timeout=2)
