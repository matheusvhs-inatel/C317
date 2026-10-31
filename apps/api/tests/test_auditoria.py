"""Consulta da trilha de auditoria (#36): ordem, autoria, filtro, paginação e acesso."""

from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from config import settings
from database import get_db
from main import app
from models.relatorio import Auditoria
from models.usuario import Usuario
from services.auth import emitir_token

INICIO = datetime(2026, 10, 1, 12, tzinfo=timezone.utc)
URL = "/api/v1/admin/auditoria"


@pytest.fixture
def api_auditoria(monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret", SecretStr(token_urlsafe(48)))
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as db:
        db.exec_driver_sql("ATTACH DATABASE ':memory:' AS app")
    for modelo in (Usuario, Auditoria):
        modelo.__table__.create(engine)
    headers = {}
    with Session(engine) as db:
        for indice, papel in enumerate(("admin", "editor", "leitor"), 1):
            usuario = Usuario(
                id=indice,
                nome=f"Gestor {papel}",
                email=f"{papel}@example.org",
                senha_hash="hash-nao-utilizado-neste-teste",
                papel=papel,
                ativo=True,
            )
            db.add(usuario)
            headers[papel] = {"Authorization": "Bearer " + emitir_token(usuario).access_token}
        eventos = [
            (2, "recebeu", "relatorio", "1", {"numero": 1, "ano": 2026}),
            (2, "recebeu", "upload", "10", {"tipo_dado": "fluxo", "linhas_aceitas": 3, "rejeicoes": [{"linha": 2, "motivo": 'visitantes inválido: "x"'}]}),
            (1, "solicitou_publicacao", "upload", "10", {"execucao_id": 5}),
            (None, "publicou", "versao", "20261001-abc", {"uploads": [10], "linhas": 3}),
            (None, "publicou", "relatorio", "1", {"versao": "20261001-abc"}),
            (1, "excluiu", "upload", "10", {"nome_arquivo": "fluxo.csv", "tipo_dado": "fluxo", "sha256": "ab12cd34"}),
        ]
        for minuto, (usuario_id, acao, entidade, entidade_id, detalhe) in enumerate(eventos):
            db.add(
                Auditoria(
                    usuario_id=usuario_id,
                    acao=acao,
                    entidade=entidade,
                    entidade_id=entidade_id,
                    detalhe=detalhe,
                    ocorrido_em=INICIO + timedelta(minutes=minuto),
                )
            )
        db.commit()

    def get_test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    try:
        with TestClient(app) as client:
            yield client, headers
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.mark.parametrize("papel", ["admin", "editor"])
def test_lista_do_mais_recente_ao_mais_antigo_com_autor(api_auditoria, papel):
    client, headers = api_auditoria
    resposta = client.get(URL, headers=headers[papel])
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"
    pagina = resposta.json()
    assert pagina["total"] == 6
    assert [(e["acao"], e["entidade"]) for e in pagina["itens"]] == [
        ("excluiu", "upload"),
        ("publicou", "relatorio"),
        ("publicou", "versao"),
        ("solicitou_publicacao", "upload"),
        ("recebeu", "upload"),
        ("recebeu", "relatorio"),
    ]
    publicacao, pedido = pagina["itens"][2], pagina["itens"][3]
    # Publicação feita pelo pipeline não tem autor; o pedido tem quem pediu.
    assert publicacao["autor"] is None
    assert publicacao["detalhe"] == {"uploads": [10], "linhas": 3}
    assert pedido["autor"] == {"nome": "Gestor admin", "email": "admin@example.org"}
    assert set(pedido) == {"id", "ocorrido_em", "acao", "entidade", "entidade_id", "autor", "detalhe", "retirado", "excluido"}


def test_filtra_por_entidade(api_auditoria):
    client, headers = api_auditoria
    pagina = client.get(URL, params={"entidade": "upload"}, headers=headers["editor"]).json()
    assert pagina["total"] == 3
    assert {e["entidade_id"] for e in pagina["itens"]} == {"10"}


def test_marca_eventos_do_item_excluido(api_auditoria):
    """Eventos antigos de um upload excluído não podem oferecer retirada (registro não existe)."""
    client, headers = api_auditoria
    pagina = client.get(URL, params={"entidade": "upload"}, headers=headers["admin"]).json()
    recebimento = next(e for e in pagina["itens"] if e["acao"] == "recebeu")
    assert recebimento["excluido"] is True
    assert recebimento["retirado"] is False
    relatorio = client.get(URL, params={"entidade": "relatorio"}, headers=headers["admin"]).json()
    assert all(e["excluido"] is False for e in relatorio["itens"])


def test_nao_expoe_detalhes_de_rejeicao_na_trilha(api_auditoria):
    client, headers = api_auditoria
    pagina = client.get(URL, params={"entidade": "upload"}, headers=headers["editor"]).json()
    recebimento = next(e for e in pagina["itens"] if e["acao"] == "recebeu")
    assert recebimento["detalhe"] == {"tipo_dado": "fluxo", "linhas_aceitas": 3}


def test_pagina_com_limite_e_deslocamento(api_auditoria):
    client, headers = api_auditoria
    primeira = client.get(URL, params={"limite": 2}, headers=headers["admin"]).json()
    segunda = client.get(URL, params={"limite": 2, "deslocamento": 2}, headers=headers["admin"]).json()
    assert primeira["total"] == segunda["total"] == 6
    ids = [e["id"] for e in primeira["itens"] + segunda["itens"]]
    assert len(ids) == len(set(ids)) == 4


@pytest.mark.parametrize(
    "params",
    [{"entidade": "usuario"}, {"limite": 0}, {"limite": 101}, {"deslocamento": -1}],
)
def test_parametros_invalidos(api_auditoria, params):
    client, headers = api_auditoria
    assert client.get(URL, params=params, headers=headers["admin"]).status_code == 422


def test_exige_sessao_de_admin_ou_editor(api_auditoria):
    client, headers = api_auditoria
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=headers["leitor"]).status_code == 403
