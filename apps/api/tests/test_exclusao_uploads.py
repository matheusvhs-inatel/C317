"""Exclusão de envios pendentes: registro, execuções e planilha da landing.

Toda a suíte roda em SQLite isolado e nunca toca a rede: `storage.remover_objeto`
é stubado e o caminho removido é conferido nas chamadas.
"""

from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from config import settings
from database import get_db
from main import app
from models.execucao_pipeline import ExecucaoPipeline
from models.relatorio import Auditoria
from models.upload import Upload
from models.usuario import Usuario
from services import storage
from services.auth import emitir_token


def novo_engine():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as db:
        db.exec_driver_sql("ATTACH DATABASE ':memory:' AS app")
    for modelo in (Usuario, Upload, ExecucaoPipeline, Auditoria):
        modelo.__table__.create(engine)
    return engine


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret", SecretStr(token_urlsafe(48)))
    engine = novo_engine()
    with Session(engine) as db:
        db.add_all(
            [
                Usuario(
                    id=1,
                    nome="Admin",
                    email="admin@example.org",
                    senha_hash="hash-de-teste",
                    papel="admin",
                    ativo=True,
                ),
                Usuario(
                    id=2,
                    nome="Editor",
                    email="editor@example.org",
                    senha_hash="hash-de-teste",
                    papel="editor",
                    ativo=True,
                ),
                Usuario(
                    id=3,
                    nome="Inativo",
                    email="inativo@example.org",
                    senha_hash="hash-de-teste",
                    papel="admin",
                    ativo=False,
                ),
                Usuario(
                    id=4,
                    nome="Leitor",
                    email="leitor@example.org",
                    senha_hash="hash-de-teste",
                    papel="leitor",
                    ativo=True,
                ),
            ]
        )
        db.commit()

    def get_test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture
def remocao(monkeypatch):
    """Substitui a remoção do objeto no Storage; nunca toca a rede."""
    estado = {"chamadas": [], "erro": None}

    def stub(caminho):
        estado["chamadas"].append(caminho)
        if estado["erro"] is not None:
            raise estado["erro"]

    monkeypatch.setattr(storage, "remover_objeto", stub)
    return estado


def token_do(engine, usuario_id):
    with Session(engine) as db:
        return "Bearer " + emitir_token(db.get(Usuario, usuario_id)).access_token


def criar_upload(engine, status="em_revisao", usuario_id=2, hash_sha256=None):
    caminho = f"landing/{token_urlsafe(4)}.csv"
    with Session(engine) as db:
        upload = Upload(
            usuario_id=usuario_id,
            nome_arquivo="fluxo.csv",
            caminho_landing=caminho,
            hash_sha256=hash_sha256 or token_urlsafe(32),
            tipo_dado="fluxo",
            status=status,
        )
        db.add(upload)
        db.commit()
        return upload.id, caminho


def excluir(client, upload_id, headers):
    return client.delete(f"/api/v1/admin/uploads/{upload_id}", headers=headers)


def test_caminho_feliz_apaga_registro_execucoes_e_planilha(api, remocao):
    client, engine = api
    upload_id, caminho = criar_upload(engine)
    headers = {"Authorization": token_do(engine, 2)}
    with Session(engine) as db:
        db.add(ExecucaoPipeline(upload_id=upload_id, status="sucesso"))
        db.add(ExecucaoPipeline(upload_id=upload_id, status="falha"))
        db.commit()

    resposta = excluir(client, upload_id, headers)

    assert resposta.status_code == 204
    assert resposta.headers["Cache-Control"] == "no-store"
    assert remocao["chamadas"] == [caminho]
    with Session(engine) as db:
        assert db.get(Upload, upload_id) is None
        assert (
            db.scalar(
                select(ExecucaoPipeline).where(
                    ExecucaoPipeline.upload_id == upload_id
                )
            )
            is None
        )
        auditoria = db.scalar(
            select(Auditoria).where(Auditoria.entidade_id == str(upload_id))
        )
    assert auditoria.acao == "excluiu"
    assert auditoria.entidade == "upload"
    assert auditoria.usuario_id == 2
    assert auditoria.detalhe["nome_arquivo"] == "fluxo.csv"
    assert auditoria.detalhe["tipo_dado"] == "fluxo"


def test_rascunho_tambem_pode_ser_descartado(api, remocao):
    client, engine = api
    upload_id, _ = criar_upload(engine, status="rascunho")
    resposta = excluir(client, upload_id, {"Authorization": token_do(engine, 2)})
    assert resposta.status_code == 204
    with Session(engine) as db:
        assert db.get(Upload, upload_id) is None


def test_publicado_e_rejeitado_sao_historico_e_dao_409(api, remocao):
    client, engine = api
    headers = {"Authorization": token_do(engine, 2)}
    for status in ("publicado", "rejeitado"):
        upload_id, _ = criar_upload(engine, status=status)
        assert excluir(client, upload_id, headers).status_code == 409
        with Session(engine) as db:
            assert db.get(Upload, upload_id) is not None
    assert remocao["chamadas"] == []


@pytest.mark.parametrize("ativo", ["enfileirado", "executando"])
def test_execucao_ativa_bloqueia_a_exclusao(api, remocao, ativo):
    client, engine = api
    upload_id, _ = criar_upload(engine)
    with Session(engine) as db:
        db.add(ExecucaoPipeline(upload_id=upload_id, status=ativo))
        db.commit()
    resposta = excluir(client, upload_id, {"Authorization": token_do(engine, 2)})
    assert resposta.status_code == 409
    assert remocao["chamadas"] == []
    with Session(engine) as db:
        assert db.get(Upload, upload_id) is not None


def test_execucao_do_cron_sem_upload_tambem_bloqueia(api, remocao):
    """Um run do cron (upload_id NULL) pode já ter baixado a planilha: bloqueia."""
    client, engine = api
    upload_id, _ = criar_upload(engine)
    with Session(engine) as db:
        db.add(ExecucaoPipeline(upload_id=None, status="executando"))
        db.commit()
    assert (
        excluir(client, upload_id, {"Authorization": token_do(engine, 2)}).status_code
        == 409
    )
    with Session(engine) as db:
        assert db.get(Upload, upload_id) is not None


def test_sem_sessao_ou_sessao_ruim_nem_consulta(api, remocao):
    client, engine = api
    upload_id, _ = criar_upload(engine)
    assert excluir(client, upload_id, {}).status_code == 401
    assert excluir(client, upload_id, {"Authorization": "Bearer x"}).status_code == 401
    assert (
        excluir(client, upload_id, {"Authorization": token_do(engine, 3)}).status_code
        == 401
    )
    assert (
        excluir(client, upload_id, {"Authorization": token_do(engine, 4)}).status_code
        == 403
    )
    assert remocao["chamadas"] == []
    with Session(engine) as db:
        assert db.get(Upload, upload_id) is not None


def test_identificador_invalido_e_inexistente(api, remocao):
    client, engine = api
    headers = {"Authorization": token_do(engine, 2)}
    assert excluir(client, 0, headers).status_code == 422
    assert excluir(client, -1, headers).status_code == 422
    assert excluir(client, "abc", headers).status_code == 422
    assert excluir(client, 9223372036854775808, headers).status_code == 422
    assert excluir(client, 999999, headers).status_code == 404
    assert remocao["chamadas"] == []


def test_falha_no_storage_nao_altera_nada(api, remocao):
    client, engine = api
    upload_id, caminho = criar_upload(engine)
    remocao["erro"] = storage.StorageError("Storage indisponível")
    resposta = excluir(client, upload_id, {"Authorization": token_do(engine, 2)})
    assert resposta.status_code == 502
    assert remocao["chamadas"] == [caminho]
    with Session(engine) as db:
        assert db.get(Upload, upload_id).status == "em_revisao"
        assert db.scalar(select(Auditoria)) is None


def test_falha_de_commit_preserva_o_registro_excluivel(api, remocao):
    """Commit recusado depois da remoção: o registro fica e a exclusão repete."""
    client, engine = api
    upload_id, caminho = criar_upload(engine)
    headers = {"Authorization": token_do(engine, 2)}

    class SessaoQuebrada(Session):
        def commit(self):
            raise SQLAlchemyError("falha simulada de commit")

    fabrica = sessionmaker(class_=SessaoQuebrada, bind=engine, autoflush=False)

    def get_broken_db():
        with fabrica() as db:
            yield db

    original = app.dependency_overrides[get_db]
    app.dependency_overrides[get_db] = get_broken_db
    try:
        resposta = excluir(client, upload_id, headers)
    finally:
        app.dependency_overrides[get_db] = original
    assert resposta.status_code == 503
    assert remocao["chamadas"] == [caminho]
    with Session(engine) as db:
        assert db.get(Upload, upload_id) is not None

    # Remover um objeto que já saiu do Storage não é erro: a segunda tentativa conclui.
    assert excluir(client, upload_id, headers).status_code == 204
    assert remocao["chamadas"] == [caminho, caminho]
    with Session(engine) as db:
        assert db.get(Upload, upload_id) is None


def test_falha_de_escrita_preserva_upload_e_nao_grava_auditoria(api, remocao):
    client, engine = api
    upload_id, _ = criar_upload(engine)
    headers = {"Authorization": token_do(engine, 2)}

    class SessaoQuebrada(Session):
        def flush(self, *args, **kwargs):
            raise SQLAlchemyError("falha simulada de escrita")

    fabrica = sessionmaker(class_=SessaoQuebrada, bind=engine, autoflush=False)

    def get_broken_db():
        with fabrica() as db:
            yield db

    app.dependency_overrides[get_db] = get_broken_db
    try:
        resposta = excluir(client, upload_id, headers)
    finally:
        app.dependency_overrides.clear()
    assert resposta.status_code == 503
    with Session(engine) as db:
        assert db.get(Upload, upload_id) is not None
        assert db.scalar(select(Auditoria)) is None


def test_exclusao_pega_o_mesmo_advisory_lock_do_iniciar(api, remocao, monkeypatch):
    """No Postgres a exclusão segura o advisory lock 31733 do `iniciar` do publisher.

    SQLite não conhece a função, então o teste finge o dialeto: a tentativa do
    SELECT já prova que o lock é pedido antes de tocar o upload — é ele que
    impede um run novo de baixar a planilha entre a checagem e a remoção.
    """
    client, engine = api
    upload_id, _ = criar_upload(engine)
    capturado = []
    original = Session.execute

    def espiar(self, statement, *args, **kwargs):
        capturado.append(statement)
        return original(self, statement, *args, **kwargs)

    monkeypatch.setattr(Session, "execute", espiar)
    monkeypatch.setattr(engine.dialect, "name", "postgresql")

    resposta = excluir(client, upload_id, {"Authorization": token_do(engine, 2)})

    assert resposta.status_code == 503
    assert remocao["chamadas"] == []
    assert any(
        "pg_advisory_xact_lock(31733)" in str(stmt) for stmt in capturado
    )


def test_hash_liberado_permite_reenvio_da_mesma_planilha(api, remocao):
    client, engine = api
    upload_id, _ = criar_upload(engine, hash_sha256="hash-da-planilha")
    assert (
        excluir(client, upload_id, {"Authorization": token_do(engine, 2)}).status_code
        == 204
    )
    # A unicidade do hash saiu junto com a linha: a planilha corrigida pode voltar.
    criar_upload(engine, hash_sha256="hash-da-planilha")
