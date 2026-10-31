"""Solicitação de publicação de uploads (#32): fila persistida e disparo simulado.

Toda a suíte roda em SQLite isolado e nunca toca a rede: o transporte HTTP do
GitHub Actions é stubado em `github_actions.urlopen` e o serviço em
`github_actions.disparar`.
"""

import json
from secrets import token_urlsafe
from urllib.error import HTTPError, URLError

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import create_engine, event, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from config import Settings, settings
from database import get_db
from main import app
from models.execucao_pipeline import ExecucaoPipeline
from models.relatorio import Auditoria
from models.upload import Upload
from models.usuario import Usuario
from services import github_actions
from services import uploads as uploads_service
from services.auth import emitir_token

SECRETO = "ghp_segredo-exclusivo-dos-testes"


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
def disparo(monkeypatch):
    """Substitui o disparo do workflow; nunca toca a rede."""
    estado = {"chamadas": [], "erro": None, "dentro": None}

    def stub(upload_id):
        estado["chamadas"].append(upload_id)
        if estado["dentro"] is not None:
            estado["dentro"]()
        if estado["erro"] is not None:
            raise estado["erro"]

    monkeypatch.setattr(github_actions, "disparar", stub)
    return estado


def token_do(engine, usuario_id):
    with Session(engine) as db:
        return "Bearer " + emitir_token(db.get(Usuario, usuario_id)).access_token


def criar_upload(engine, status="em_revisao", usuario_id=2):
    with Session(engine) as db:
        upload = Upload(
            usuario_id=usuario_id,
            nome_arquivo="fluxo.csv",
            caminho_landing=f"landing/{token_urlsafe(4)}.csv",
            hash_sha256=token_urlsafe(32),
            tipo_dado="fluxo",
            status=status,
        )
        db.add(upload)
        db.commit()
        return upload.id


def publicar(client, upload_id, headers):
    return client.post(
        f"/api/v1/admin/uploads/{upload_id}/publicar", headers=headers
    )


def test_caminho_feliz_persiste_execucao_antes_do_disparo(api, disparo):
    client, engine = api
    upload_id = criar_upload(engine)
    headers = {"Authorization": token_do(engine, 2)}

    def dentro_do_disparo():
        # A execução já precisa estar confirmada quando o workflow é acionado:
        # uma segunda solicitação deve encontrá-la em vez de disparar de novo.
        with Session(engine) as db:
            execucao = db.scalar(
                select(ExecucaoPipeline).where(
                    ExecucaoPipeline.upload_id == upload_id
                )
            )
            assert execucao is not None
            assert execucao.status == "enfileirado"

    disparo["dentro"] = dentro_do_disparo
    resposta = publicar(client, upload_id, headers)
    assert resposta.status_code == 202
    assert resposta.headers["Cache-Control"] == "no-store"
    with Session(engine) as db:
        execucao = db.scalar(
            select(ExecucaoPipeline).where(ExecucaoPipeline.upload_id == upload_id)
        )
        auditoria = db.scalar(
            select(Auditoria).where(Auditoria.entidade_id == str(upload_id))
        )
        upload = db.get(Upload, upload_id)
    corpo = resposta.json()
    assert corpo == {
        "execucao_id": execucao.id,
        "upload_id": upload_id,
        "status": "enfileirado",
        "modo": "workflow_dispatch",
        "mensagem": uploads_service.MENSAGEM_DISPATCH,
    }
    assert disparo["chamadas"] == [upload_id]
    assert auditoria.usuario_id == 2
    assert auditoria.acao == "solicitou_publicacao"
    assert auditoria.entidade == "upload"
    assert auditoria.detalhe == {"execucao_id": execucao.id}
    # O upload segue em revisão: quem confirma a publicação é a conciliação (#33).
    assert upload.status == "em_revisao"
    assert execucao.run_id_gh is None


def test_admin_tambem_solicita_publicacao(api, disparo):
    client, engine = api
    upload_id = criar_upload(engine)
    resposta = publicar(
        client, upload_id, {"Authorization": token_do(engine, 1)}
    )
    assert resposta.status_code == 202
    assert disparo["chamadas"] == [upload_id]


@pytest.mark.parametrize("status", ["enfileirado", "executando", "sucesso", "falha"])
def test_listagem_reflete_execucao_ativa_apos_reabrir_painel(api, status):
    client, engine = api
    upload_id = criar_upload(engine)
    outro_id = criar_upload(engine)
    with Session(engine) as db:
        db.add(ExecucaoPipeline(upload_id=upload_id, status=status))
        db.add(ExecucaoPipeline(upload_id=None, status="executando"))
        db.commit()
    resposta = client.get(
        "/api/v1/admin/uploads", headers={"Authorization": token_do(engine, 2)}
    )
    assert resposta.status_code == 200
    uploads = {u["id"]: u for u in resposta.json()}
    assert uploads[upload_id]["execucao_ativa"] is (status in uploads_service.STATUS_ATIVOS)
    assert uploads[outro_id]["execucao_ativa"] is False


def test_conflito_de_publicacao_pode_ser_reconciliado_pela_listagem(api, disparo):
    client, engine = api
    upload_id = criar_upload(engine)
    headers = {"Authorization": token_do(engine, 2)}
    assert publicar(client, upload_id, headers).status_code == 202
    assert publicar(client, upload_id, headers).status_code == 409
    assert client.get("/api/v1/admin/uploads", headers=headers).json()[0]["execucao_ativa"] is True
    assert disparo["chamadas"] == [upload_id]


def test_sem_sessao_ou_sessao_ruim_nem_consulta(api, disparo):
    client, engine = api
    upload_id = criar_upload(engine)
    assert publicar(client, upload_id, {}).status_code == 401
    assert publicar(client, upload_id, {"Authorization": "Bearer x"}).status_code == 401
    # Usuário inativo e papel fora de admin/editor são rejeitados antes do serviço.
    assert (
        publicar(client, upload_id, {"Authorization": token_do(engine, 3)}).status_code
        == 401
    )
    assert (
        publicar(client, upload_id, {"Authorization": token_do(engine, 4)}).status_code
        == 403
    )
    assert disparo["chamadas"] == []


def test_identificador_invalido_e_inexistente(api, disparo):
    client, engine = api
    headers = {"Authorization": token_do(engine, 2)}
    assert publicar(client, 0, headers).status_code == 422
    assert publicar(client, -1, headers).status_code == 422
    assert publicar(client, "abc", headers).status_code == 422
    # Um inteiro acima do bigint (9223372036854775807) também é recusado.
    assert publicar(client, 9223372036854775808, headers).status_code == 422
    assert publicar(client, 999999, headers).status_code == 404
    assert disparo["chamadas"] == []


def test_422_segue_o_contrato_http_validation_error(api, disparo):
    client, engine = api
    headers = {"Authorization": token_do(engine, 2)}
    resposta = publicar(client, "abc", headers)
    assert resposta.status_code == 422
    detalhe = resposta.json()["detail"]
    # Erros de validação devolvem uma lista de ocorrências, não uma mensagem única.
    assert isinstance(detalhe, list)
    assert detalhe and detalhe[0]["loc"][:2] == ["path", "upload_id"]
    resposta_422 = app.openapi()["paths"][
        "/api/v1/admin/uploads/{upload_id}/publicar"
    ]["post"]["responses"]["422"]["content"]["application/json"]["schema"]
    assert resposta_422 == {"$ref": "#/components/schemas/HTTPValidationError"}


def test_upload_fora_de_revisao_e_execucao_ativa_dao_409(api, disparo):
    client, engine = api
    headers = {"Authorization": token_do(engine, 2)}
    for status in ("rascunho", "publicado", "rejeitado"):
        assert publicar(client, criar_upload(engine, status), headers).status_code == 409
    for ativo in ("enfileirado", "executando"):
        upload_id = criar_upload(engine)
        with Session(engine) as db:
            db.add(ExecucaoPipeline(upload_id=upload_id, status=ativo))
            db.commit()
        assert publicar(client, upload_id, headers).status_code == 409
    assert disparo["chamadas"] == []


def test_execucao_terminal_permite_nova_solicitacao(api, disparo):
    client, engine = api
    headers = {"Authorization": token_do(engine, 2)}
    for terminal in ("sucesso", "falha"):
        upload_id = criar_upload(engine)
        with Session(engine) as db:
            db.add(ExecucaoPipeline(upload_id=upload_id, status=terminal))
            db.commit()
        assert publicar(client, upload_id, headers).status_code == 202
    assert len(disparo["chamadas"]) == 2


def test_segunda_solicitacao_do_mesmo_upload_nao_dispara_de_novo(api, disparo):
    client, engine = api
    headers = {"Authorization": token_do(engine, 2)}
    upload_id = criar_upload(engine)
    assert publicar(client, upload_id, headers).status_code == 202
    resposta = publicar(client, upload_id, headers)
    assert resposta.status_code == 409
    assert disparo["chamadas"] == [upload_id]


def test_publicacao_nao_altera_status_nem_linhas_do_upload(api, disparo):
    client, engine = api
    upload_id = criar_upload(engine)
    with Session(engine) as db:
        upload = db.get(Upload, upload_id)
        upload.linhas_aceitas = 120
        upload.linhas_rejeitadas = 3
        db.commit()
    assert (
        publicar(client, upload_id, {"Authorization": token_do(engine, 2)}).status_code
        == 202
    )
    with Session(engine) as db:
        upload = db.get(Upload, upload_id)
        assert upload.status == "em_revisao"
        assert upload.linhas_aceitas == 120
        assert upload.linhas_rejeitadas == 3


def test_select_do_upload_compila_for_update_no_postgres(api, disparo, monkeypatch):
    """O serviço pede FOR UPDATE ao banco; a serialização real exige PostgreSQL.

    SQLite ignora a cláusula (é no-op), então aqui só se confere que o SELECT
    emitido pelo serviço compila com FOR UPDATE no dialeto PostgreSQL — não é um
    teste de concorrência real.
    """
    capturado = []
    original = Session.scalar

    def espiar(self, statement, *args, **kwargs):
        capturado.append(statement)
        return original(self, statement, *args, **kwargs)

    monkeypatch.setattr(Session, "scalar", espiar)
    client, engine = api
    upload_id = criar_upload(engine)
    assert (
        publicar(client, upload_id, {"Authorization": token_do(engine, 2)}).status_code
        == 202
    )
    sql_upload = next(
        str(stmt.compile(dialect=postgresql.dialect()))
        for stmt in capturado
        if "FROM app.upload" in str(stmt)
    )
    assert "FOR UPDATE" in sql_upload


def test_falha_de_commit_nao_dispara_e_preserva_upload(api, disparo, monkeypatch):
    client, engine = api
    upload_id = criar_upload(engine)
    headers = {"Authorization": token_do(engine, 2)}

    class SessaoQuebrada(Session):
        def commit(self):
            raise SQLAlchemyError("falha simulada de commit")

    fabrica = sessionmaker(class_=SessaoQuebrada, bind=engine, autoflush=False)

    def get_broken_db():
        with fabrica() as db:
            yield db

    app.dependency_overrides[get_db] = get_broken_db
    try:
        resposta = publicar(client, upload_id, headers)
    finally:
        app.dependency_overrides.clear()
    assert resposta.status_code == 503
    assert disparo["chamadas"] == []
    with Session(engine) as db:
        assert (
            db.scalar(
                select(ExecucaoPipeline).where(
                    ExecucaoPipeline.upload_id == upload_id
                )
            )
            is None
        )
        assert db.get(Upload, upload_id).status == "em_revisao"
        assert db.scalar(select(Auditoria)) is None


def test_falha_na_auditoria_desfaz_tambem_a_execucao(api, disparo):
    """Erro no flush da auditoria (depois da execução) faz rollback dos dois."""
    client, engine = api
    upload_id = criar_upload(engine)
    headers = {"Authorization": token_do(engine, 2)}

    def bloquear_auditoria(session, flush_context, instances):
        if any(isinstance(obj, Auditoria) for obj in session.new):
            raise SQLAlchemyError("falha simulada de auditoria")

    event.listen(Session, "before_flush", bloquear_auditoria)
    try:
        resposta = publicar(client, upload_id, headers)
    finally:
        event.remove(Session, "before_flush", bloquear_auditoria)
    assert resposta.status_code == 503
    assert disparo["chamadas"] == []
    with Session(engine) as db:
        assert db.scalar(select(ExecucaoPipeline)) is None
        assert db.scalar(select(Auditoria)) is None
        assert db.get(Upload, upload_id).status == "em_revisao"


def test_falha_de_registro_nao_dispara(api, disparo):
    client, engine = api
    upload_id = criar_upload(engine)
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
        resposta = publicar(client, upload_id, headers)
    finally:
        app.dependency_overrides.clear()
    assert resposta.status_code == 503
    assert disparo["chamadas"] == []
    with Session(engine) as db:
        assert db.scalar(select(ExecucaoPipeline)) is None


def test_dispatch_error_responde_202_com_fallback_do_cron(api, disparo):
    client, engine = api
    headers = {"Authorization": token_do(engine, 2)}
    for erro in (
        github_actions.DispatchError("sem token"),
        github_actions.DispatchError("recusou"),
        github_actions.DispatchError("indisponível"),
    ):
        upload_id = criar_upload(engine)
        disparo["erro"] = erro
        resposta = publicar(client, upload_id, headers)
        assert resposta.status_code == 202
        corpo = resposta.json()
        assert corpo["status"] == "enfileirado"
        assert corpo["modo"] == "cron"
        assert "30 minutos" in corpo["mensagem"]
        assert SECRETO not in resposta.text
        with Session(engine) as db:
            execucao = db.scalar(
                select(ExecucaoPipeline).where(
                    ExecucaoPipeline.upload_id == upload_id
                )
            )
            assert execucao.status == "enfileirado"
            assert db.get(Upload, upload_id).status == "em_revisao"
        disparo["erro"] = None


# --------------------------------------------------------- adaptador GitHub Actions


class RespostaStub:
    def __init__(self, status):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


@pytest.mark.parametrize("upload_id, esperado", [(42, "42"), (None, "")])
def test_disparo_monta_requisicao_assinada_e_aceita_so_204(monkeypatch, upload_id, esperado):
    captura = {}

    def urlopen_stub(requisicao, timeout=None):
        captura["requisicao"] = requisicao
        captura["timeout"] = timeout
        return RespostaStub(204)

    monkeypatch.setattr(github_actions, "urlopen", urlopen_stub)
    monkeypatch.setattr(
        settings, "gh_dispatch_token", SecretStr(SECRETO)
    )
    monkeypatch.setattr(settings, "gh_dispatch_repo", "matheusvhs/C317")
    monkeypatch.setattr(settings, "gh_dispatch_workflow", "pipeline.yml")
    monkeypatch.setattr(settings, "gh_dispatch_ref", "main")

    github_actions.disparar(upload_id)

    req = captura["requisicao"]
    assert req.full_url == (
        "https://api.github.com/repos/matheusvhs/C317"
        "/actions/workflows/pipeline.yml/dispatches"
    )
    assert req.get_method() == "POST"
    assert req.get_header("Authorization") == f"Bearer {SECRETO}"
    assert req.get_header("Accept") == "application/vnd.github+json"
    assert req.get_header("X-github-api-version") == "2022-11-28"
    assert req.get_header("Content-type") == "application/json"
    assert json.loads(req.data) == {"ref": "main", "inputs": {"upload_id": esperado}}
    assert captura["timeout"] == 10


def test_disparo_rejeita_status_inesperado_e_erros_http(monkeypatch):
    monkeypatch.setattr(settings, "gh_dispatch_token", SecretStr(SECRETO))

    for codigo in (200, 201, 302):
        monkeypatch.setattr(
            github_actions,
            "urlopen",
            lambda req, timeout=None, _c=codigo: RespostaStub(_c),
        )
        with pytest.raises(github_actions.DispatchError):
            github_actions.disparar(1)

    for codigo in (401, 403, 404, 422, 429, 500):
        def recusa(req, timeout=None, _c=codigo):
            raise HTTPError(req.full_url, _c, "erro", {}, None)

        monkeypatch.setattr(github_actions, "urlopen", recusa)
        with pytest.raises(github_actions.DispatchError):
            github_actions.disparar(1)


def test_disparo_erro_de_rede_e_timeout(monkeypatch):
    monkeypatch.setattr(settings, "gh_dispatch_token", SecretStr(SECRETO))
    for erro in (URLError("sem rota"), TimeoutError("estourou"), OSError("caiu")):
        def falha(req, timeout=None, _e=erro):
            raise _e

        monkeypatch.setattr(github_actions, "urlopen", falha)
        with pytest.raises(github_actions.DispatchError):
            github_actions.disparar(1)


def test_disparo_sem_token_nao_toca_a_rede(monkeypatch):
    chamadas = []
    monkeypatch.setattr(settings, "gh_dispatch_token", SecretStr(""))
    monkeypatch.setattr(
        github_actions, "urlopen", lambda *a, **k: chamadas.append(True)
    )
    with pytest.raises(github_actions.DispatchError) as erro:
        github_actions.disparar(1)
    assert chamadas == []
    assert SECRETO not in str(erro.value)


def test_opener_nao_segue_redirecionamento():
    handler = github_actions._SemRedirecionamento()
    assert handler.redirect_request(None, None, 302, "", {}, "https://evil") is None


def test_erros_nao_expoem_corpo_nem_token(monkeypatch):
    monkeypatch.setattr(settings, "gh_dispatch_token", SecretStr(SECRETO))

    def recusa(req, timeout=None):
        raise HTTPError(req.full_url, 403, SECRETO, {}, None)

    monkeypatch.setattr(github_actions, "urlopen", recusa)
    with pytest.raises(github_actions.DispatchError) as erro:
        github_actions.disparar(1)
    assert SECRETO not in str(erro.value)


# ------------------------------------------------------------------- settings


def test_settings_rejeitam_valores_inseguros():
    for repo in ("", "a", "a/b/c", "a b/c", "../x", "a?b/c"):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, gh_dispatch_repo=repo)
    for workflow in ("", "x", "../p.yml", "a/b.yml", "p.txt", "p.yml "):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, gh_dispatch_workflow=workflow)
    for ref in ("", "  ", "main\nX-Github", "main\ttab"):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, gh_dispatch_ref=ref)
    ok = Settings(
        _env_file=None,
        gh_dispatch_repo="matheusvhs/C317",
        gh_dispatch_workflow="pipeline.yml",
        gh_dispatch_ref="feat/x",
    )
    assert ok.gh_dispatch_workflow == "pipeline.yml"


def test_token_nunca_aparece_em_representacao():
    cfg = Settings(_env_file=None, gh_dispatch_token=SECRETO)
    for texto in (repr(cfg.gh_dispatch_token), repr(cfg), str(cfg)):
        assert SECRETO not in texto
