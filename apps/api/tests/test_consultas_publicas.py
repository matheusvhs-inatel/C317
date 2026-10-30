"""Contrato HTTP das consultas públicas com dados isolados de teste."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import get_db
from main import app


@pytest.fixture(params=["sqlite", "postgresql"])
def api(request):
    if request.param == "postgresql":
        engine = request.getfixturevalue("engine_pg")
    else:
        engine = create_engine(
            "sqlite+pysqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    with engine.begin() as db:
        if request.param == "sqlite":
            db.exec_driver_sql("ATTACH DATABASE ':memory:' AS serving")
            db.exec_driver_sql("""
                CREATE TABLE serving.indicador (
                    indicador_id text, nome text, unidade text, descricao text,
                    fonte text, metodologia text, periodicidade text
                )
            """)
            db.exec_driver_sql("""
                CREATE TABLE serving.serie (
                    indicador_id text, periodo date, setor text, valor numeric,
                    fonte text, atualizado_em text
                )
            """)
            db.exec_driver_sql("""
                CREATE TABLE serving.resumo_card (
                    indicador_id text, valor_atual numeric, variacao_pct numeric, periodo_ref date
                )
            """)
            db.exec_driver_sql("""
                CREATE TABLE serving.versao (
                    versao text, gerado_em text, linhas bigint, checksum text
                )
            """)
        db.exec_driver_sql("""
            INSERT INTO serving.indicador VALUES
                ('leitos', 'Leitos disponíveis', 'leitos', NULL,
                 'Dados simulados para demonstração', NULL, 'mensal'),
                ('visitantes', 'Visitantes', 'visitantes', 'Fluxo mensal',
                 'Dados simulados para demonstração', 'Contagem mensal', 'mensal')
        """)
        db.exec_driver_sql("""
            INSERT INTO serving.serie VALUES
                ('leitos', '2026-06-01', 'total', 90,
                 'Dados simulados para demonstração', '2026-07-01T12:00:00Z'),
                ('leitos', '2026-07-01', 'total', 100,
                 'Dados simulados para demonstração', '2026-08-01T12:00:00Z'),
                ('leitos', '2026-07-01', 'hospedagem', 70,
                 'Dados simulados para demonstração', '2026-08-01T12:00:00Z')
        """)
        db.exec_driver_sql("""
            INSERT INTO serving.resumo_card VALUES
                ('leitos', 100, 11.1, '2026-07-01'),
                ('visitantes', NULL, NULL, NULL)
        """)
        db.exec_driver_sql("""
            INSERT INTO serving.versao (versao, gerado_em, linhas, checksum) VALUES
                ('seed', '2026-07-01T12:00:00Z', 3, 'checksum-seed'),
                ('publicada', '2026-08-01T12:00:00Z', 3, 'checksum-publicada')
        """)

    def get_test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        app.dependency_overrides.clear()
        if request.param == "sqlite":
            engine.dispose()


def test_catalogo_e_cards_publicados(api):
    client, _ = api
    indicadores = client.get("/api/v1/indicadores")
    assert indicadores.status_code == 200
    assert [item["indicador_id"] for item in indicadores.json()] == [
        "leitos",
        "visitantes",
    ]
    assert indicadores.json()[0]["fonte"] == "Dados simulados para demonstração"
    assert indicadores.json()[0]["metodologia"] is None

    cards = client.get("/api/v1/dashboard/resumo")
    assert cards.status_code == 200
    assert cards.json() == [
        {
            "indicador_id": "leitos",
            "valor_atual": 100.0,
            "variacao_pct": 11.1,
            "periodo_ref": "2026-07-01",
        },
        {
            "indicador_id": "visitantes",
            "valor_atual": None,
            "variacao_pct": None,
            "periodo_ref": None,
        },
    ]


def test_serie_filtrada_preserva_fonte_e_atualizacao(api):
    client, _ = api
    resposta = client.get(
        "/api/v1/series",
        params={
            "indicador": "leitos",
            "de": "2026-07-01",
            "ate": "2026-07-01",
            "setor": "total",
        },
    )
    assert resposta.status_code == 200
    assert resposta.json() == [
        {
            "indicador_id": "leitos",
            "periodo": "2026-07-01",
            "setor": "total",
            "valor": 100.0,
            "fonte": "Dados simulados para demonstração",
            "atualizado_em": "2026-08-01T12:00:00Z",
        }
    ]

    sem_dados = client.get(
        "/api/v1/series", params={"indicador": "leitos", "setor": "outro"}
    )
    assert sem_dados.status_code == 200
    assert sem_dados.json() == []

    sem_setor = client.get("/api/v1/series", params={"indicador": "leitos"})
    assert [(p["periodo"], p["setor"]) for p in sem_setor.json()] == [
        ("2026-06-01", "total"),
        ("2026-07-01", "hospedagem"),
        ("2026-07-01", "total"),
    ]


def test_intervalo_invalido(api):
    client, _ = api
    resposta = client.get(
        "/api/v1/series",
        params={"indicador": "leitos", "de": "2026-08-01", "ate": "2026-07-01"},
    )
    assert resposta.status_code == 422
    assert (
        client.get(
            "/api/v1/series", params={"indicador": "leitos", "de": "invalida"}
        ).status_code
        == 422
    )
    assert client.get("/api/v1/series").status_code == 422


@pytest.mark.parametrize(
    ("filtros", "esperado"),
    [
        ({"de": "2026-07-01"}, [("2026-07-01", "hospedagem"), ("2026-07-01", "total")]),
        ({"ate": "2026-06-01"}, [("2026-06-01", "total")]),
        ({"setor": "hospedagem"}, [("2026-07-01", "hospedagem")]),
        ({"de": "2027-01-01"}, []),
        ({"indicador": "inexistente"}, []),
        ({"setor": "total' OR 1=1 --"}, []),
    ],
)
def test_filtros_independentes_e_valores_sem_correspondencia(api, filtros, esperado):
    client, _ = api
    resposta = client.get("/api/v1/series", params={"indicador": "leitos", **filtros})
    assert resposta.status_code == 200
    assert [(p["periodo"], p["setor"]) for p in resposta.json()] == esperado


def test_versao_mais_recente_e_ausencia_de_publicacao(api):
    client, engine = api
    resposta = client.get("/api/v1/meta/atualizacao")
    assert resposta.status_code == 200
    assert resposta.json() == {
        "versao": "publicada",
        "gerado_em": "2026-08-01T12:00:00Z",
    }

    with engine.begin() as db:
        db.exec_driver_sql("DELETE FROM serving.versao")
    resposta = client.get("/api/v1/meta/atualizacao")
    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Nenhuma publicação disponível"}


def test_openapi_documenta_as_quatro_consultas(api):
    client, _ = api
    contrato = client.get("/openapi.json").json()
    for caminho in (
        "/api/v1/indicadores",
        "/api/v1/series",
        "/api/v1/dashboard/resumo",
        "/api/v1/meta/atualizacao",
    ):
        assert caminho in contrato["paths"]
    parametros = contrato["paths"]["/api/v1/series"]["get"]["parameters"]
    assert {item["name"] for item in parametros} == {"indicador", "de", "ate", "setor"}
    assert {"Indicador", "PontoSerie", "ResumoCard", "Atualizacao"} <= set(
        contrato["components"]["schemas"]
    )
