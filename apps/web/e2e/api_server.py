"""API real e PostgreSQL exclusivos do E2E público; Storage HTTP local em memória."""

import hashlib
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

import psycopg
from psycopg import sql
from pypdf import PdfWriter
import uvicorn

API_ROOT = Path(__file__).resolve().parents[2] / "api"
SOURCE = "Dados fictícios do E2E"


def create_pdf(title):
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.add_metadata({"/Title": title})
    writer.write(output)
    return output.getvalue()


def create_storage():
    objects = {
        "relatorios/e2e-2026.pdf": create_pdf("Relatório E2E de turismo"),
        "relatorios/e2e-2025.pdf": create_pdf("Relatório anterior do E2E"),
    }
    key = token_urlsafe(32)
    token = token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, body, content_type="application/json", attachment=False):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            if attachment:
                self.send_header("Content-Disposition", 'attachment; filename="relatorio.pdf"')
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if self.headers.get("Authorization") != f"Bearer {key}" or self.headers.get("apikey") != key:
                return self.respond(403, b"{}")
            prefix = "/storage/v1/object/sign/c317/"
            name = unquote(self.path.removeprefix(prefix))
            payload = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            if not self.path.startswith(prefix) or name not in objects:
                return self.respond(404, b"{}")
            if json.loads(payload) != {"expiresIn": 300}:
                return self.respond(400, b"{}")
            signed = f"/object/sign/c317/{name}?token={token}"
            self.respond(200, json.dumps({"signedURL": signed}).encode())

        def do_GET(self):
            url = urlsplit(self.path)
            prefix = "/storage/v1/object/sign/c317/"
            name = unquote(url.path.removeprefix(prefix))
            params = parse_qs(url.query)
            if not url.path.startswith(prefix) or params.get("token") != [token] or name not in objects:
                return self.respond(404, b"{}")
            self.respond(200, objects[name], "application/pdf", attachment=params.get("download") == ["relatorio.pdf"])

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    return server, key, hashlib.sha256(objects["relatorios/e2e-2026.pdf"]).hexdigest()


def seed(dsn):
    with psycopg.connect(dsn) as db:
        # Apenas o banco novo desta execução recebe dados fictícios; o pipeline não é acionado.
        db.execute("""TRUNCATE serving.serie, serving.resumo_card, serving.indicador,
            serving.relatorio, serving.versao""")
        db.execute("""INSERT INTO serving.indicador VALUES
            ('leitos', 'Leitos disponíveis', 'leitos', 'Série fictícia', %s, 'Soma dos leitos', 'mensal'),
            ('visitantes', 'Visitantes', 'pessoas', 'Sem publicação', %s, NULL, 'mensal')""", (SOURCE, SOURCE))
        with db.cursor() as cursor:
            cursor.executemany("""INSERT INTO serving.serie VALUES
                ('leitos', %s, %s, %s, %s, '2026-10-30T12:00:00Z')""", [
                (period, sector, value, SOURCE) for period, sector, value in [
                    ("2026-01-01", "total", 100.5), ("2026-02-01", "total", 200.25),
                    ("2026-03-01", "total", 300), ("2026-02-01", "hospedagem", 25.5),
                    ("2026-03-01", "hospedagem", 75.75),
                ]
            ])
        db.execute("INSERT INTO serving.resumo_card VALUES ('leitos', 300, NULL, '2026-03-01')")
        db.execute("""INSERT INTO serving.versao VALUES
            ('e2e-publico', '2026-10-30T12:00:00Z', 5, 'checksum-ficticio')""")
        db.execute("""INSERT INTO serving.relatorio VALUES
            (1, 1, 2026, 'Relatório E2E de turismo', 'PDF fictício do E2E',
                ARRAY['turismo', 'eventos'], 'relatorios/e2e-2026.pdf'),
            (2, 1, 2025, 'Relatório anterior do E2E', NULL,
                ARRAY['economia'], 'relatorios/e2e-2025.pdf')""")


def main():
    dsn = os.environ.get("E2E_DATABASE_URL", (
        "postgresql://teste:teste-local-descartavel@127.0.0.1:15435/"
        "c317_relatorios_test?sslmode=require"
    ))
    url = urlsplit(dsn)
    if (url.scheme != "postgresql" or url.hostname not in ("127.0.0.1", "localhost")
            or url.port != 15435 or url.path != "/c317_relatorios_test"):
        raise SystemExit("E2E_DATABASE_URL deve apontar ao PostgreSQL local descartável de testes")
    session_id = os.environ["E2E_SESSION_ID"]
    name = "c317_e2e_" + uuid4().hex
    test_dsn = url._replace(path="/" + name).geturl()
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
        try:
            run = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=API_ROOT,
                env={**os.environ, "DATABASE_URL": test_dsn, "JWT_SECRET": ""}, check=False,
            )
            if run.returncode:
                raise SystemExit("Não foi possível aplicar as migrações no banco do E2E")
            seed(test_dsn)
            serve(test_dsn, session_id)
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def serve(dsn, session_id):
    sys.path.insert(0, str(API_ROOT))
    os.environ["DATABASE_URL"] = dsn
    os.environ["JWT_SECRET"] = ""
    os.environ["GH_DISPATCH_TOKEN"] = ""
    os.environ["SUPABASE_URL"] = ""
    os.environ["SUPABASE_SERVICE_ROLE_KEY"] = ""
    os.environ["CORS_ORIGINS"] = '["http://127.0.0.1:3020"]'
    from config import settings

    storage, key, pdf_hash = create_storage()
    settings.cors_origins = ["http://127.0.0.1:3020"]
    settings.cors_origin_regex = None
    settings.supabase_url = f"http://127.0.0.1:{storage.server_port}"
    settings.supabase_service_role_key = key
    settings.supabase_storage_bucket = "c317"
    from database import engine
    from main import app

    @app.get("/_e2e/identity", include_in_schema=False)
    def identity():
        return {"session_id": session_id, "storage_url": settings.supabase_url, "pdf_sha256": pdf_hash}

    thread = threading.Thread(target=storage.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8125, log_level="warning"))

    def stop_on_eof():
        sys.stdin.buffer.read()
        server.should_exit = True

    threading.Thread(target=stop_on_eof, daemon=True).start()
    try:
        server.run()
    finally:
        storage.shutdown()
        storage.server_close()
        thread.join(timeout=2)
        engine.dispose()


if __name__ == "__main__":
    main()
