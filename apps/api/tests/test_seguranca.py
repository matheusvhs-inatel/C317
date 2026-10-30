"""Abuso isolado, com relógio controlado e sem credenciais/serviços reais."""

import asyncio
from io import BytesIO
import subprocess
from unittest.mock import patch
import pytest
from fastapi import HTTPException, UploadFile
from pydantic import SecretStr
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from starlette.requests import Request
from body_limits import BodyLimits
from config import settings
from models.login_limits import LoginLimit
from services.login_limits import client_origin, check_limit
from services.relatorios_admin import ler_pdf


@pytest.fixture
def banco(monkeypatch):
    monkeypatch.setattr(
        settings, "jwt_secret", SecretStr("segredo-de-teste-que-nao-e-real-123456")
    )
    monkeypatch.setattr(settings, "login_origin_limit", 3)
    monkeypatch.setattr(settings, "login_account_limit", 2)
    monkeypatch.setattr(settings, "login_window_seconds", 60)
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.exec_driver_sql("ATTACH DATABASE ':memory:' AS app")
    LoginLimit.__table__.create(engine)
    yield engine
    engine.dispose()


def test_conta_compartilhada_e_janela_nao_estende_bloqueio(banco):
    for ip in ["192.0.2.1", "192.0.2.2"]:
        with Session(banco) as db:
            check_limit(db, "conta@example.org", ip, now=100)
    with Session(banco) as db, pytest.raises(HTTPException) as erro:
        check_limit(db, "CONTA@example.org", "192.0.2.3", now=110)
    assert erro.value.status_code == 429
    assert erro.value.headers["Retry-After"] == "50"
    with Session(banco) as db, pytest.raises(HTTPException) as erro:
        check_limit(db, "conta@example.org", "192.0.2.4", now=159)
    assert erro.value.headers["Retry-After"] == "1"
    with Session(banco) as db:
        check_limit(db, "conta@example.org", "192.0.2.5", now=160)
        chaves = list(db.scalars(select(LoginLimit.key)))
        assert all(len(key) == 64 and "@" not in key for key in chaves)


def test_origem_limita_contas_diferentes_existam_ou_nao(banco):
    for i in range(3):
        with Session(banco) as db:
            check_limit(db, f"inexistente{i}@example.org", "192.0.2.1", now=100)
    with Session(banco) as db, pytest.raises(HTTPException) as erro:
        check_limit(db, "existente@example.org", "192.0.2.1", now=101)
    assert erro.value.status_code == 429


def test_cabecalho_so_e_aceito_de_proxy_configurado(monkeypatch):
    def request(peer, xff):
        return Request(
            {
                "type": "http",
                "client": (peer, 1234),
                "headers": [(b"x-forwarded-for", xff.encode())],
            }
        )

    monkeypatch.setattr(settings, "login_trusted_proxies", [])
    assert client_origin(request("192.0.2.1", "198.51.100.99")) == "192.0.2.1"
    monkeypatch.setattr(settings, "login_trusted_proxies", ["10.0.0.0/24"])
    assert client_origin(request("10.0.0.2", "203.0.113.99, 192.0.2.1")) == "192.0.2.1"
    assert client_origin(request("10.0.0.2", "invalido")) == "10.0.0.2"


@pytest.mark.parametrize("declarado", [None, b"1", b"999999"])
def test_limite_antes_do_parser_com_tamanho_ausente_ou_falso(monkeypatch, declarado):
    monkeypatch.setattr(settings, "relatorio_max_bytes", 1)

    async def caso():
        chamado = False
        saida = []

        async def downstream(scope, receive, send):
            nonlocal chamado
            chamado = True

        mensagens = iter(
            [{"type": "http.request", "body": b"x" * 65538, "more_body": False}]
        )

        async def receive():
            return next(mensagens)

        async def send(msg):
            saida.append(msg)

        headers = [] if declarado is None else [(b"content-length", declarado)]
        await BodyLimits(downstream)(
            {
                "type": "http",
                "method": "POST",
                "path": "/api/v1/admin/relatorios",
                "headers": headers,
            },
            receive,
            send,
        )
        assert not chamado
        assert saida[0]["status"] == 413

    asyncio.run(caso())


def test_pdf_timeout_e_isolado_sem_expor_parser(pdf_valido):
    with patch(
        "services.relatorios_admin.subprocess.run",
        side_effect=subprocess.TimeoutExpired("worker", 5),
    ):
        with pytest.raises(HTTPException) as erro:
            ler_pdf(
                UploadFile(
                    file=BytesIO(pdf_valido),
                    headers={"content-type": "application/pdf"},
                )
            )
    assert erro.value.status_code == 415


def test_link_assinado_solicita_download_sem_expor_erros(monkeypatch):
    import json
    from urllib.error import HTTPError
    from urllib.parse import parse_qs, urlsplit
    from services import storage
    class Resposta(BytesIO):
        pass
    monkeypatch.setattr(settings, "supabase_url", "https://storage.example.org")
    monkeypatch.setattr(storage, "urlopen", lambda *args, **kwargs: Resposta(json.dumps({"signedURL":"/object/sign/c317/r.pdf?token=teste"}).encode()))
    query = parse_qs(urlsplit(storage.url_assinada("r.pdf")).query)
    assert query == {"token":["teste"],"download":["relatorio.pdf"]}
    def erro(*args, **kwargs):
        raise HTTPError("https://segredo.example.org", 403, "segredo", {}, BytesIO(b"segredo"))
    monkeypatch.setattr(storage, "urlopen", erro)
    with pytest.raises(storage.StorageError) as result:
        storage.url_assinada("r.pdf")
    assert str(result.value) == "Storage respondeu HTTP 403"
