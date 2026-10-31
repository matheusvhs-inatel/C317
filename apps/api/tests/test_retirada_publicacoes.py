"""Retirada mantém a origem e auditoria, bloqueia corrida e sinaliza fallback."""
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from models.execucao_pipeline import ExecucaoPipeline
from models.relatorio import Auditoria, RelatorioAdministrativo
from models.upload import Upload
from services import github_actions
import test_exclusao_uploads as fixtures

api = fixtures.api
criar_upload = fixtures.criar_upload
token_do = fixtures.token_do

URL = "/api/v1/admin/auditoria"


@pytest.mark.parametrize("entidade", ["upload", "relatorio"])
def test_retira_sem_apagar_origem_e_impede_repeticao(api, monkeypatch, entidade):
    client, engine = api
    chamadas = []
    monkeypatch.setattr(github_actions, "disparar", chamadas.append)
    if entidade == "upload":
        item_id, _ = criar_upload(engine, status="publicado")
        modelo = Upload
    else:
        RelatorioAdministrativo.__table__.create(engine)
        modelo = RelatorioAdministrativo
        with Session(engine) as db:
            item = modelo(numero=1, ano=2026, titulo="Relatório", tags=[], url_pdf="reports/a.pdf", publicado_por=1)
            db.add(item)
            db.commit()
            item_id = item.id
    headers = {"Authorization": token_do(engine, 2)}
    resposta = client.post(f"{URL}/{entidade}/{item_id}/retirar", headers=headers)
    assert resposta.status_code == 202
    assert resposta.json()["modo"] == "workflow_dispatch"
    assert chamadas == [None]
    with Session(engine) as db:
        assert db.get(modelo, item_id) is not None
        evento = db.scalar(select(Auditoria).where(Auditoria.acao == "retirou"))
        assert evento.entidade_id == str(item_id)
        assert evento.usuario_id == 2
    eventos = client.get(URL, headers=headers).json()["itens"]
    assert eventos[0]["retirado"] is True
    assert client.post(f"{URL}/{entidade}/{item_id}/retirar", headers=headers).status_code == 409


def test_bloqueia_retirada_durante_pipeline(api):
    client, engine = api
    item_id, _ = criar_upload(engine, status="publicado")
    with Session(engine) as db:
        db.add(ExecucaoPipeline(status="executando"))
        db.commit()
    resposta = client.post(f"{URL}/upload/{item_id}/retirar", headers={"Authorization": token_do(engine, 2)})
    assert resposta.status_code == 409


def test_solicitacao_enfileirada_nao_bloqueia_retirada(api, monkeypatch):
    """Solicitação sem run vinculado ainda não baixou landing nenhuma: a retirada
    registrada agora já vale para a montagem do próximo ciclo."""
    client, engine = api
    monkeypatch.setattr(github_actions, "disparar", lambda _: None)
    item_id, _ = criar_upload(engine, status="publicado")
    with Session(engine) as db:
        db.add(ExecucaoPipeline(status="enfileirado", upload_id=item_id))
        db.commit()
    resposta = client.post(f"{URL}/upload/{item_id}/retirar", headers={"Authorization": token_do(engine, 2)})
    assert resposta.status_code == 202


def test_publicacao_pdf_sinaliza_fallback_e_exige_login(api, monkeypatch):
    client, engine = api
    def indisponivel(_):
        raise github_actions.DispatchError("indisponível")
    monkeypatch.setattr(github_actions, "disparar", indisponivel)
    assert client.post(f"{URL}/publicar").status_code == 401
    resposta = client.post(f"{URL}/publicar", headers={"Authorization": token_do(engine, 2)})
    assert resposta.status_code == 202
    assert resposta.json()["modo"] == "cron"
