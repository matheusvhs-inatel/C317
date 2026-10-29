"""Upload → publisher → consulta/download usando Postgres TLS local e Storage HTTP simulado.

Só roda com TEST_DATABASE_URL apontando ao banco descartável do Compose de relatórios.
"""

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import urlsplit
from urllib.request import urlopen

import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from main import app
from models.usuario import Usuario
from services.auth import emitir_token

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "data" / "publish"))
import publicar  # noqa: E402


@pytest.fixture(scope="module")
def banco_pg():
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Requer o Postgres descartável de scripts/relatorios/compose.yml")
    url = urlsplit(dsn)
    if (
        url.hostname not in ("127.0.0.1", "localhost")
        or url.port != 15435
        or url.path != "/c317_relatorios_test"
    ):
        pytest.fail(
            "TEST_DATABASE_URL deve apontar somente ao banco local descartável de relatórios"
        )
    ambiente = {**os.environ, "DATABASE_URL": dsn, "JWT_SECRET": ""}
    resultado = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=RAIZ / "apps" / "api",
        env=ambiente,
        capture_output=True,
        text=True,
    )
    assert resultado.returncode == 0, resultado.stderr
    yield dsn


@pytest.fixture
def api_pg(banco_pg, monkeypatch, storage_local):
    dsn = banco_pg
    with psycopg.connect(dsn) as db:
        db.execute("""TRUNCATE app.auditoria, app.relatorio, app.upload, app.execucao_pipeline,
            app.usuario, serving.relatorio, serving.serie, serving.resumo_card,
            serving.indicador, serving.versao RESTART IDENTITY CASCADE""")
    engine = create_engine(dsn.replace("postgresql://", "postgresql+psycopg://", 1))
    monkeypatch.setattr(settings, "jwt_secret", SecretStr(token_urlsafe(48)))
    with Session(engine) as db:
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
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    try:
        with TestClient(app) as client:
            yield client, dsn, headers, storage_local
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture
def gold():
    now = datetime.now(timezone.utc)
    dados = {
        "indicador": (
            [
                "indicador_id",
                "nome",
                "unidade",
                "descricao",
                "fonte",
                "metodologia",
                "periodicidade",
            ],
            [
                (
                    "teste",
                    "Indicador de teste",
                    "pessoas",
                    None,
                    "Dados simulados",
                    None,
                    "mensal",
                )
            ],
        ),
        "serie": (
            ["indicador_id", "periodo", "setor", "valor", "fonte", "atualizado_em"],
            [("teste", date(2026, 10, 1), "total", 10, "Dados simulados", now)],
        ),
        "resumo_card": (
            ["indicador_id", "valor_atual", "variacao_pct", "periodo_ref"],
            [("teste", 10, None, date(2026, 10, 1))],
        ),
    }
    return dados, ("gold-de-teste", now, 1, "gold-sem-alteracoes")


def enviar(api, pdf, numero=1):
    client, _, headers, _ = api
    return client.post(
        "/api/v1/admin/relatorios",
        headers=headers,
        data={
            "numero": str(numero),
            "ano": "2026",
            "titulo": "PDF de teste",
            "tags": '["turismo", "eventos"]',
        },
        files={"arquivo": ("relatorio.pdf", pdf, "application/pdf")},
    )


def snapshot(dsn):
    with psycopg.connect(dsn) as db:
        return {
            table: db.execute(f"SELECT * FROM serving.{table} ORDER BY 1").fetchall()
            for table in ("indicador", "serie", "resumo_card", "relatorio", "versao")
        }


def test_fluxo_pdf_so_fica_publico_apos_publisher(api_pg, pdf_valido, gold):
    client, dsn, _, storage = api_pg
    dados, versao = gold
    inicial = publicar.publicar(dsn, dados, versao, False)
    resposta = enviar(api_pg, pdf_valido)
    assert resposta.status_code == 201
    assert client.get("/api/v1/relatorios").json() == []
    assert client.get("/api/v1/meta/atualizacao").json()["versao"] == inicial
    nova = publicar.publicar(dsn, dados, versao, False)
    assert nova and nova != inicial
    assert client.get("/api/v1/relatorios").json() == [
        {
            "id": resposta.json()["id"],
            "numero": 1,
            "ano": 2026,
            "titulo": "PDF de teste",
            "resumo": None,
            "tags": ["turismo", "eventos"],
        }
    ]
    download = client.get(
        f"/api/v1/relatorios/{resposta.json()['id']}/download", follow_redirects=False
    )
    assert download.status_code == 307
    with urlopen(download.headers["location"]) as spool:
        assert spool.headers["Content-Type"] == "application/pdf"
        assert spool.read() == pdf_valido
    assert storage.chamadas[-1][0] == "POST"
    assert b'"expiresIn": 300' in storage.chamadas[-1][3]
    with psycopg.connect(dsn) as db:
        assert db.execute(
            "SELECT acao, entidade FROM app.auditoria ORDER BY id"
        ).fetchall() == [
            ("publicou", "versao"),
            ("recebeu", "relatorio"),
            ("publicou", "versao"),
            ("publicou", "relatorio"),
        ]
    assert publicar.publicar(dsn, dados, versao, False) is False


def test_mudanca_so_de_metadados_e_remocao_tambem_publicam(api_pg, pdf_valido, gold):
    client, dsn, _, _ = api_pg
    dados, versao = gold
    assert enviar(api_pg, pdf_valido).status_code == 201
    primeira = publicar.publicar(dsn, dados, versao, False)
    with psycopg.connect(dsn) as db:
        db.execute(
            "UPDATE app.relatorio SET titulo='Título corrigido', tags=ARRAY['novo tema']"
        )
    segunda = publicar.publicar(dsn, dados, versao, False)
    assert segunda and segunda != primeira
    assert client.get("/api/v1/relatorios").json()[0]["titulo"] == "Título corrigido"
    assert client.get("/api/v1/relatorios").json()[0]["tags"] == ["novo tema"]
    with psycopg.connect(dsn) as db:
        db.execute("DELETE FROM app.relatorio")
    assert publicar.publicar(dsn, dados, versao, False)
    assert client.get("/api/v1/relatorios").json() == []


def test_falha_ao_copiar_relatorio_preserva_todo_serving(api_pg, pdf_valido, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    assert enviar(api_pg, pdf_valido).status_code == 201
    publicar.publicar(dsn, dados, versao, False)
    anterior = snapshot(dsn)
    assert enviar(api_pg, pdf_valido, numero=2).status_code == 201
    with psycopg.connect(dsn) as db:
        db.execute(
            "ALTER TABLE serving.relatorio ADD CONSTRAINT bloqueio_teste CHECK (numero < 2)"
        )
    try:
        with pytest.raises(psycopg.errors.CheckViolation):
            publicar.publicar(dsn, dados, versao, False)
        assert snapshot(dsn) == anterior
    finally:
        with psycopg.connect(dsn) as db:
            db.execute("ALTER TABLE serving.relatorio DROP CONSTRAINT bloqueio_teste")


def test_publishers_concorrentes_criam_uma_unica_versao(api_pg, pdf_valido, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    assert enviar(api_pg, pdf_valido).status_code == 201
    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(
            executor.map(
                lambda _: publicar.publicar(dsn, dados, versao, False), range(2)
            )
        )
    assert sum(bool(resultado) for resultado in resultados) == 1
    with psycopg.connect(dsn) as db:
        assert db.execute("SELECT count(*) FROM serving.versao").fetchone()[0] == 1


def test_recebimentos_concorrentes_respeitam_unicidade_do_banco(api_pg, pdf_valido):
    _, dsn, _, storage = api_pg
    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(
            executor.map(lambda _: enviar(api_pg, pdf_valido).status_code, range(2))
        )
    assert sorted(resultados) == [201, 409]
    assert len(storage.objetos) == 1
    with psycopg.connect(dsn) as db:
        assert db.execute("SELECT count(*) FROM app.relatorio").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM app.auditoria").fetchone()[0] == 1


def test_auditoria_de_publicacao_tambem_participa_do_rollback(api_pg, pdf_valido, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    assert enviar(api_pg, pdf_valido).status_code == 201
    publicar.publicar(dsn, dados, versao, False)
    anterior = snapshot(dsn)
    assert enviar(api_pg, pdf_valido, numero=2).status_code == 201
    with psycopg.connect(dsn) as db:
        db.execute("""ALTER TABLE app.auditoria ADD CONSTRAINT bloqueio_auditoria_teste
            CHECK (acao <> 'publicou' OR entidade_id <> '2')""")
    try:
        with pytest.raises(psycopg.errors.CheckViolation):
            publicar.publicar(dsn, dados, versao, False)
        assert snapshot(dsn) == anterior
    finally:
        with psycopg.connect(dsn) as db:
            db.execute(
                "ALTER TABLE app.auditoria DROP CONSTRAINT bloqueio_auditoria_teste"
            )


def test_forcar_preserva_semantica_e_nao_duplica_auditoria_do_relatorio(
    api_pg, pdf_valido, gold
):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    assert enviar(api_pg, pdf_valido).status_code == 201
    inicial = publicar.publicar(dsn, dados, versao, False)
    nova = publicar.publicar(dsn, dados, versao, True)
    assert nova and nova != inicial
    with psycopg.connect(dsn) as db:
        assert (
            db.execute(
                "SELECT count(*) FROM app.auditoria"
                " WHERE acao='publicou' AND entidade='relatorio'"
            ).fetchone()[0]
            == 1
        )


def test_publicacao_dos_dados_registra_versao_e_uploads(api_pg, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    publicada = publicar.publicar(dsn, dados, versao, False, [7, 9])
    with psycopg.connect(dsn) as db:
        evento = db.execute(
            "SELECT usuario_id, acao, entidade, entidade_id, detalhe FROM app.auditoria"
        ).fetchall()
    assert len(evento) == 1
    usuario_id, acao, entidade, entidade_id, detalhe = evento[0]
    # Publicação automática: sem usuário; quem pediu está no solicitou_publicacao do upload.
    assert (usuario_id, acao, entidade, entidade_id) == (None, "publicou", "versao", publicada)
    assert detalhe["uploads"] == [7, 9] and detalhe["linhas"] == versao[2]
    assert detalhe["checksum"] and publicada.endswith(detalhe["checksum"][:12])
    # Sem mudança, nenhuma versão nova e nenhum evento novo.
    assert publicar.publicar(dsn, dados, versao, False, [7, 9]) is False
    with psycopg.connect(dsn) as db:
        assert db.execute("SELECT count(*) FROM app.auditoria").fetchone()[0] == 1


@pytest.mark.parametrize("missing_prior_audit", [False, True])
@pytest.mark.parametrize("new_uploads", [[8, 9], []])
def test_provenance_changes_keep_serving_and_do_not_duplicate_events(
    api_pg, gold, missing_prior_audit, new_uploads
):
    _, dsn, _, _ = api_pg
    data, version = gold
    published = publicar.publicar(dsn, data, version, False, [7, 9])
    previous = snapshot(dsn)
    if missing_prior_audit:
        # Versões publicadas antes da implantação da trilha não têm evento de origem.
        with psycopg.connect(dsn) as db:
            db.execute("DELETE FROM app.auditoria")
    assert publicar.publicar(dsn, data, version, False, new_uploads) is False
    assert snapshot(dsn) == previous
    with psycopg.connect(dsn) as db:
        events = db.execute(
            "SELECT entidade_id, detalhe FROM app.auditoria"
            " WHERE acao='atualizou_procedencia'"
        ).fetchall()
    assert len(events) == 1
    assert events[0][0] == published
    assert events[0][1]["uploads"] == new_uploads
    assert events[0][1]["checksum"] == previous["versao"][0][3]
    assert publicar.publicar(dsn, data, version, False, new_uploads[::-1]) is False
    with psycopg.connect(dsn) as db:
        assert db.execute(
            "SELECT count(*) FROM app.auditoria WHERE acao='atualizou_procedencia'"
        ).fetchone()[0] == 1


def test_receipt_and_publication_events_preserve_author_snapshots(api_pg, pdf_valido, gold):
    client, dsn, headers, _ = api_pg
    data, version = gold
    assert enviar(api_pg, pdf_valido).status_code == 201
    with psycopg.connect(dsn) as db:
        db.execute("UPDATE app.usuario SET nome='Gestor na publicação', email='novo@example.org'")
    publicar.publicar(dsn, data, version, False)
    with psycopg.connect(dsn) as db:
        db.execute("UPDATE app.usuario SET nome='Cadastro atual', email='atual@example.org'")
    for _ in range(2):
        response = client.get("/api/v1/admin/auditoria", headers=headers)
        assert response.status_code == 200
        events = response.json()["itens"]
        receipt = next(e for e in events if e["acao"] == "recebeu")
        publication = next(
            e for e in events if e["entidade"] == "relatorio" and e["acao"] == "publicou"
        )
        assert receipt["autor"] == {"nome": "Gestor de teste", "email": "gestor@example.org"}
        assert publication["autor"] == {"nome": "Gestor na publicação", "email": "novo@example.org"}
        assert all("autor" not in e["detalhe"] for e in events)


def test_provenance_audit_failure_keeps_serving_unchanged(api_pg, gold):
    _, dsn, _, _ = api_pg
    data, version = gold
    publicar.publicar(dsn, data, version, False, [7])
    previous = snapshot(dsn)
    with psycopg.connect(dsn) as db:
        db.execute("""ALTER TABLE app.auditoria ADD CONSTRAINT blocked_provenance_test
            CHECK (acao <> 'atualizou_procedencia')""")
    try:
        with pytest.raises(psycopg.errors.CheckViolation):
            publicar.publicar(dsn, data, version, False, [8])
        assert snapshot(dsn) == previous
        with psycopg.connect(dsn) as db:
            assert db.execute("SELECT count(*) FROM app.auditoria").fetchone()[0] == 1
    finally:
        with psycopg.connect(dsn) as db:
            db.execute("ALTER TABLE app.auditoria DROP CONSTRAINT blocked_provenance_test")


def test_limite_login_compartilhado_entre_sessoes_postgres(api_pg, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from fastapi import HTTPException
    from services.login_limits import check_limit
    _, dsn, _, _ = api_pg
    monkeypatch.setattr(settings, "login_account_limit", 3)
    engine = create_engine(dsn.replace("postgresql://", "postgresql+psycopg://", 1))
    def tentativa(indice):
        with Session(engine) as db:
            try:
                check_limit(db, "concorrente@example.org", f"192.0.2.{indice+1}", now=100)
                return 200
            except HTTPException as erro:
                return erro.status_code
    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            resultados = list(pool.map(tentativa, range(8)))
        assert resultados.count(200) == 3
        assert resultados.count(429) == 5
        with Session(engine) as db:
            check_limit(db, "concorrente@example.org", "192.0.2.99", now=100+settings.login_window_seconds)
    finally:
        engine.dispose()
