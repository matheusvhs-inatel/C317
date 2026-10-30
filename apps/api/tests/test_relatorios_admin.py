"""Contrato multipart, autorização, validações e falhas no recebimento de PDFs."""

import hashlib
from io import BytesIO
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pypdf import PdfWriter
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from config import settings
from database import get_db
from main import app
from models.relatorio import Auditoria, RelatorioAdministrativo
from models.usuario import Usuario
from services.auth import emitir_token


@pytest.fixture
def api_relatorios(monkeypatch, storage_local):
    monkeypatch.setattr(settings, "jwt_secret", SecretStr(token_urlsafe(48)))
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as db:
        db.exec_driver_sql("PRAGMA foreign_keys=ON")
        db.exec_driver_sql("ATTACH DATABASE ':memory:' AS app")
        db.exec_driver_sql("ATTACH DATABASE ':memory:' AS serving")
        db.exec_driver_sql("CREATE TABLE serving.relatorio (id integer)")
        db.exec_driver_sql("INSERT INTO serving.relatorio VALUES (999)")
    for tabela in (
        Usuario.__table__,
        RelatorioAdministrativo.__table__,
        Auditoria.__table__,
    ):
        tabela.create(engine)
    headers = {}
    with Session(engine) as db:
        for indice, papel in enumerate(("admin", "editor"), 1):
            usuario = Usuario(
                id=indice,
                nome=papel,
                email=f"{papel}@example.org",
                senha_hash="hash-nao-utilizado-neste-teste",
                papel=papel,
                ativo=True,
            )
            db.add(usuario)
            headers[papel] = {
                "Authorization": "Bearer " + emitir_token(usuario).access_token
            }
        db.commit()

    def get_test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    try:
        with TestClient(app) as client:
            yield client, engine, headers, storage_local
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def enviar(client, pdf, headers, **campos):
    dados = {
        "numero": "1",
        "ano": "2026",
        "titulo": " Relatório de teste ",
        "resumo": " Resumo ",
        "tags": '[" turismo ", "eventos"]',
    }
    dados.update(campos)
    return client.post(
        "/api/v1/admin/relatorios",
        data=dados,
        files={"arquivo": ("../../original.pdf", pdf, "application/pdf")},
        headers=headers,
    )


@pytest.mark.parametrize("papel", ["admin", "editor"])
def test_recebe_pdf_privado_e_auditoria_sem_alterar_serving(
    api_relatorios, pdf_valido, papel
):
    client, engine, headers, storage = api_relatorios
    resposta = enviar(client, pdf_valido, headers[papel])
    assert resposta.status_code == 201
    assert set(resposta.json()) == {"id"}
    with Session(engine) as db:
        relatorio = db.get(RelatorioAdministrativo, resposta.json()["id"])
        assert (
            relatorio.numero,
            relatorio.ano,
            relatorio.titulo,
            relatorio.resumo,
        ) == (1, 2026, "Relatório de teste", "Resumo")
        assert relatorio.tags == ["turismo", "eventos"]
        assert (
            relatorio.url_pdf.startswith("relatorios/")
            and ".." not in relatorio.url_pdf
        )
        assert storage.objetos == {relatorio.url_pdf: pdf_valido}
        auditoria = db.scalar(select(Auditoria))
        assert auditoria.usuario_id == relatorio.publicado_por
        assert auditoria.acao == "recebeu" and auditoria.entidade == "relatorio"
        assert auditoria.entidade_id == str(relatorio.id)
        assert auditoria.detalhe["sha256"] == hashlib.sha256(pdf_valido).hexdigest()
        assert auditoria.detalhe["bytes"] == len(pdf_valido)
        assert db.execute(text("SELECT id FROM serving.relatorio")).scalars().all() == [
            999
        ]


def test_sem_sessao_nao_armazena_arquivo(api_relatorios, pdf_valido):
    client, _, _, storage = api_relatorios
    assert enviar(client, pdf_valido, {}).status_code == 401
    assert not storage.objetos


def test_numero_e_ano_duplicados_nao_sobrescrevem_pdf(api_relatorios, pdf_valido):
    client, _, headers, storage = api_relatorios
    assert enviar(client, pdf_valido, headers["admin"]).status_code == 201
    anterior = dict(storage.objetos)
    assert enviar(client, pdf_valido, headers["admin"]).status_code == 409
    assert storage.objetos == anterior
    assert enviar(client, pdf_valido, headers["admin"], ano="2025").status_code == 201


@pytest.mark.parametrize(
    "campos",
    [
        {"numero": "0"},
        {"numero": "2147483648"},
        {"ano": "2101"},
        {"titulo": "   "},
        {"tags": "nao-e-json"},
        {"tags": '["turismo", " TURISMO "]'},
        {"tags": '[""]'},
        {"tags": "[1]"},
        {"tags": '{"tema":"turismo"}'},
    ],
)
def test_metadados_invalidos_nao_gravam_nada(api_relatorios, pdf_valido, campos):
    client, engine, headers, storage = api_relatorios
    assert enviar(client, pdf_valido, headers["admin"], **campos).status_code == 422
    assert not storage.objetos
    with Session(engine) as db:
        assert db.scalar(select(RelatorioAdministrativo)) is None


@pytest.mark.parametrize("conteudo", [b"", b"nao-e-pdf", b"%PDF-1.7\narquivo truncado"])
def test_pdf_invalido_e_recusado(api_relatorios, conteudo):
    client, _, headers, storage = api_relatorios
    assert enviar(client, conteudo, headers["admin"]).status_code == 415
    assert not storage.objetos


@pytest.mark.parametrize("protegido", [False, True])
def test_pdf_sem_paginas_ou_com_senha_e_recusado(api_relatorios, protegido):
    client, _, headers, storage = api_relatorios
    arquivo = BytesIO()
    escritor = PdfWriter()
    if protegido:
        escritor.add_blank_page(width=72, height=72)
        escritor.encrypt("senha-exclusiva-do-teste")
    escritor.write(arquivo)
    assert enviar(client, arquivo.getvalue(), headers["admin"]).status_code == 415
    assert not storage.objetos


def test_limite_de_tamanho(api_relatorios, pdf_valido, monkeypatch):
    client, _, headers, storage = api_relatorios
    monkeypatch.setattr(settings, "relatorio_max_bytes", len(pdf_valido) - 1)
    assert enviar(client, pdf_valido, headers["admin"]).status_code == 413
    assert not storage.objetos
    monkeypatch.setattr(settings, "relatorio_max_bytes", len(pdf_valido))
    assert enviar(client, pdf_valido, headers["admin"]).status_code == 201


def test_falha_storage_faz_rollback_sem_expor_chave(api_relatorios, pdf_valido):
    client, engine, headers, storage = api_relatorios
    storage.falhar_envio = True
    resposta = enviar(client, pdf_valido, headers["admin"])
    assert resposta.status_code == 502
    assert settings.supabase_service_role_key not in resposta.text
    with Session(engine) as db:
        assert db.scalar(select(RelatorioAdministrativo)) is None
        assert db.scalar(select(Auditoria)) is None


def test_falha_auditoria_desfaz_recebimento_e_remove_pdf(api_relatorios, pdf_valido):
    client, engine, headers, storage = api_relatorios

    def falhar(sessao, *_):
        if any(isinstance(item, Auditoria) for item in sessao.new):
            raise SQLAlchemyError("falha simulada")

    event.listen(Session, "before_flush", falhar)
    try:
        assert enviar(client, pdf_valido, headers["admin"]).status_code == 503
    finally:
        event.remove(Session, "before_flush", falhar)
    assert not storage.objetos
    assert any(chamada[0] == "DELETE" for chamada in storage.chamadas)
    with Session(engine) as db:
        assert db.scalar(select(RelatorioAdministrativo)) is None
        assert db.scalar(select(Auditoria)) is None


def test_commit_incerto_preserva_arquivo_para_conciliacao(
    api_relatorios, pdf_valido, monkeypatch
):
    client, engine, headers, storage = api_relatorios

    def falhar(_):
        raise SQLAlchemyError("conexão perdida na confirmação")

    monkeypatch.setattr(Session, "commit", falhar)
    assert enviar(client, pdf_valido, headers["admin"]).status_code == 503
    assert len(storage.objetos) == 1
    with Session(engine) as db:
        assert db.scalar(select(RelatorioAdministrativo)) is None


@pytest.mark.parametrize("excesso", ["arquivos", "campos", "campo_grande"])
def test_multipart_tem_limites_antes_do_servico(api_relatorios, pdf_valido, excesso):
    client, _, headers, storage = api_relatorios
    dados = {"numero":"9", "ano":"2026", "titulo":"Relatório"}
    arquivos = [("arquivo", ("relatorio.pdf", pdf_valido, "application/pdf"))]
    if excesso == "arquivos":
        arquivos.append(("outro", ("outro.pdf", pdf_valido, "application/pdf")))
    elif excesso == "campos":
        dados.update({f"extra{i}":"x" for i in range(9)})
    else:
        dados["titulo"] = "x" * 16385
    resposta = client.post("/api/v1/admin/relatorios", headers=headers["editor"], data=dados, files=arquivos)
    assert resposta.status_code == 400
    assert not storage.objetos


def test_validacao_nao_alega_sanitizar_conteudo_ativo():
    from pypdf.generic import DictionaryObject, NameObject, TextStringObject
    from services.relatorios_admin import ler_pdf
    from starlette.datastructures import Headers, UploadFile
    escritor = PdfWriter()
    escritor.add_blank_page(width=72, height=72)
    escritor._root_object.update({NameObject("/OpenAction"): DictionaryObject({
        NameObject("/S"):NameObject("/JavaScript"),
        NameObject("/JS"):TextStringObject("/* marcador de teste, sem ação */"),
    })})
    saida = BytesIO()
    escritor.write(saida)
    conteudo = saida.getvalue()
    assert ler_pdf(UploadFile(file=BytesIO(conteudo), headers=Headers({"content-type":"application/pdf"}))) == conteudo
