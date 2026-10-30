"""Recebimento de planilhas (#30): validação espelhada do silver, landing e falhas.

Roda em SQLite isolado com o Storage HTTP local de conftest.py; nunca toca a rede.
"""

import hashlib
from datetime import datetime
from io import BytesIO
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from openpyxl.worksheet._read_only import ReadOnlyWorksheet
from pydantic import SecretStr
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from config import settings
from database import get_db
from main import app
from models.execucao_pipeline import ExecucaoPipeline
from models.relatorio import Auditoria
from models.upload import Upload
from models.usuario import Usuario
from services import planilhas
from services.auth import emitir_token

HOSPEDAGEM = (
    "periodo;cnpj;estabelecimento;leitos;ocupacao_pct\n"
    "2026-01;00.000.001/0001-00;Hotel Ipê;24;58,5\n"
    "2026-01;123;Pousada Sem CNPJ;10;40\n"
    "\n"
    "2026/2;00000002000100;Pousada Sapucaí;12;61.5\n"
    "02/2026;00000003000100;Hotel Vale;;70\n"
)


@pytest.fixture
def api_uploads(monkeypatch, storage_local):
    monkeypatch.setattr(settings, "jwt_secret", SecretStr(token_urlsafe(48)))
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as db:
        db.exec_driver_sql("ATTACH DATABASE ':memory:' AS app")
    for modelo in (Usuario, Upload, Auditoria, ExecucaoPipeline):
        modelo.__table__.create(engine)
    headers = {}
    with Session(engine) as db:
        for indice, papel in enumerate(("admin", "editor", "leitor"), 1):
            usuario = Usuario(
                id=indice,
                nome=papel,
                email=f"{papel}@example.org",
                senha_hash="hash-nao-utilizado-neste-teste",
                papel=papel,
                ativo=True,
            )
            db.add(usuario)
            headers[papel] = {"Authorization": "Bearer " + emitir_token(usuario).access_token}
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


def enviar(client, headers, conteudo, tipo="hospedagem", nome="ocupacao.csv"):
    if isinstance(conteudo, str):
        conteudo = conteudo.encode("utf-8")
    return client.post(
        "/api/v1/admin/uploads",
        data={"tipo_dado": tipo},
        files={"arquivo": (nome, conteudo, "application/octet-stream")},
        headers=headers,
    )


@pytest.mark.parametrize("papel", ["admin", "editor"])
def test_csv_valido_vai_para_a_landing_com_rejeicoes_e_auditoria(api_uploads, papel):
    client, engine, headers, storage = api_uploads
    resposta = enviar(client, headers[papel], HOSPEDAGEM)
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["status"] == "em_revisao"
    assert (corpo["linhas_aceitas"], corpo["linhas_rejeitadas"]) == (2, 2)
    # Cabeçalho é a linha 1; a linha em branco conta na numeração, mas não é dado.
    assert corpo["rejeicoes"] == [
        {"linha": 3, "motivo": 'cnpj inválido: "123"'},
        {"linha": 6, "motivo": "leitos vazio ou ausente"},
    ]
    caminho = f"landing/hospedagem/{corpo['id']}__ocupacao.csv"
    assert list(storage.objetos) == [caminho]
    assert storage.objetos[caminho].decode("utf-8").splitlines() == [
        "periodo;cnpj;estabelecimento;leitos;ocupacao_pct",
        "2026-01;00.000.001/0001-00;Hotel Ipê;24;58,5",
        "2026-01;123;Pousada Sem CNPJ;10;40",
        "2026/2;00000002000100;Pousada Sapucaí;12;61.5",
        "02/2026;00000003000100;Hotel Vale;;70",
    ]
    with Session(engine) as db:
        upload = db.get(Upload, corpo["id"])
        assert upload.caminho_landing == caminho
        assert upload.hash_sha256 == hashlib.sha256(storage.objetos[caminho]).hexdigest()
        assert upload.status == "em_revisao" and upload.nome_arquivo == "ocupacao.csv"
        auditoria = db.scalar(select(Auditoria))
        assert (auditoria.acao, auditoria.entidade) == ("recebeu", "upload")
        assert auditoria.entidade_id == str(upload.id)
        assert auditoria.usuario_id == upload.usuario_id
        assert auditoria.detalhe["sha256"] == upload.hash_sha256
        assert auditoria.detalhe["linhas_rejeitadas"] == 2
        assert auditoria.detalhe["rejeicoes"] == corpo["rejeicoes"]


def test_motivos_com_nulos_sao_escapados_antes_da_auditoria(api_uploads):
    client, engine, headers, storage = api_uploads
    resposta = enviar(
        client, headers["editor"], "periodo;visitantes\n2026-01;10\n2026-02;erro\x00\n",
        "fluxo", "fluxo.csv",
    )
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert (corpo["linhas_aceitas"], corpo["linhas_rejeitadas"]) == (1, 1)
    assert corpo["rejeicoes"] == [{"linha": 3, "motivo": r'visitantes inválido: "erro\u0000"'}]
    with Session(engine) as db:
        auditoria = db.scalar(select(Auditoria))
        assert auditoria.detalhe["rejeicoes"] == corpo["rejeicoes"]
    detalhe = client.get(
        f"/api/v1/admin/uploads/{corpo['id']}/validacao", headers=headers["editor"]
    ).json()
    assert detalhe["rejeicoes"] == corpo["rejeicoes"]
    assert b"erro\x00" in next(iter(storage.objetos.values()))


def test_validacao_de_cada_upload_persiste_apos_novo_envio(api_uploads):
    client, _, headers, _ = api_uploads
    primeiro = enviar(client, headers["admin"], HOSPEDAGEM).json()
    segundo = enviar(
        client, headers["editor"], "periodo;visitantes\n2026-01;10\n2026-02;erro\n",
        "fluxo", "fluxo.csv",
    ).json()
    for upload in (primeiro, segundo):
        resposta = client.get(
            f"/api/v1/admin/uploads/{upload['id']}/validacao", headers=headers["editor"]
        )
        assert resposta.status_code == 200
        assert resposta.headers["Cache-Control"] == "no-store"
        assert resposta.json() == {
            "upload_id": upload["id"],
            "linhas_rejeitadas": upload["linhas_rejeitadas"],
            "rejeicoes": upload["rejeicoes"],
        }


def test_validacao_limita_amostra_persistida_a_200_motivos(api_uploads):
    client, _, headers, _ = api_uploads
    upload = enviar(
        client, headers["admin"],
        "periodo;visitantes\n2026-01;10\n" + "2026-02;erro\n" * 205,
        "fluxo", "fluxo.csv",
    ).json()
    assert upload["linhas_rejeitadas"] == 205
    detalhes = client.get(
        f"/api/v1/admin/uploads/{upload['id']}/validacao", headers=headers["admin"]
    ).json()
    assert detalhes["linhas_rejeitadas"] == 205
    assert len(detalhes["rejeicoes"]) == 200
    assert detalhes["rejeicoes"] == upload["rejeicoes"]


@pytest.mark.parametrize("rejeitadas", [0, 2])
def test_validacao_antiga_distingue_ausencia_de_motivos_de_nenhuma_rejeicao(api_uploads, rejeitadas):
    client, engine, headers, _ = api_uploads
    upload = enviar(client, headers["admin"], HOSPEDAGEM).json()
    with Session(engine) as db:
        db.get(Upload, upload["id"]).linhas_rejeitadas = rejeitadas
        registro = db.scalar(select(Auditoria))
        registro.detalhe = {k: v for k, v in registro.detalhe.items() if k != "rejeicoes"}
        db.commit()
    resposta = client.get(
        f"/api/v1/admin/uploads/{upload['id']}/validacao", headers=headers["admin"]
    )
    assert resposta.status_code == 200
    assert resposta.json()["rejeicoes"] == ([] if rejeitadas == 0 else None)


def test_validacao_exige_sessao_editor_e_upload_existente(api_uploads):
    client, _, headers, _ = api_uploads
    rota = "/api/v1/admin/uploads/1/validacao"
    assert client.get(rota).status_code == 401
    assert client.get(rota, headers=headers["leitor"]).status_code == 403
    assert client.get(rota, headers=headers["editor"]).status_code == 404
    assert client.get("/api/v1/admin/uploads/0/validacao", headers=headers["editor"]).status_code == 422


def test_csv_do_excel_em_windows_1252_e_virgula_e_normalizado(api_uploads):
    client, _, headers, storage = api_uploads
    # O "ç" em Windows-1252 é um byte inválido em UTF-8, como no CSV que o Excel salva.
    planilha = 'periodo,visitantes\r\n2026-01,1200\r\n2026-02,"1.350"\r\n2026-03,Março\r\n'
    resposta = enviar(client, headers["admin"], planilha.encode("cp1252"), "fluxo", "fluxo.csv")
    assert resposta.status_code == 201
    assert resposta.json()["rejeicoes"] == [{"linha": 4, "motivo": 'visitantes inválido: "Março"'}]
    (gravado,) = storage.objetos.values()
    assert gravado.decode("utf-8") == (
        "periodo;visitantes\n2026-01;1200\n2026-02;1.350\n2026-03;Março\n"
    )


def test_csv_com_aspas_escapadas_separador_e_quebra_de_linha_e_valido(api_uploads):
    client, _, headers, storage = api_uploads
    conteudo = (
        "periodo;cnpj;estabelecimento;leitos;ocupacao_pct\n"
        '2026-01;00000001000100;"Hotel; ""Ipê""\nCentro";24;58,5\n'
    )
    resposta = enviar(client, headers["admin"], conteudo)
    assert resposta.status_code == 201, resposta.text
    assert resposta.json()["linhas_aceitas"] == 1
    assert resposta.json()["rejeicoes"] == []
    assert list(storage.objetos.values()) == [conteudo.encode("utf-8")]


def test_xlsx_e_convertido_como_o_excel_exportaria(api_uploads):
    client, _, headers, storage = api_uploads
    livro = Workbook()
    folha = livro.active
    folha.append(["Periodo", "CNPJ", "Estabelecimento", "Leitos", "Ocupacao_pct"])
    # Data digitada vira datetime; CNPJ numérico perde os zeros; percentual vem float.
    folha.append([datetime(2026, 1, 1), 1000100, "Hotel Ipê", 24, 58.5])
    folha.append(["2026-02", "00000002000100", "Pousada", 12.0, 12.345])
    arquivo = BytesIO()
    livro.save(arquivo)
    resposta = enviar(client, headers["admin"], arquivo.getvalue(), nome="Ocupação Jan.xlsx")
    assert resposta.status_code == 201, resposta.text
    assert resposta.json()["linhas_aceitas"] == 2
    ((caminho, gravado),) = storage.objetos.items()
    assert caminho.endswith("__Ocupacao-Jan.csv")
    assert gravado.decode("utf-8").splitlines() == [
        "periodo;cnpj;estabelecimento;leitos;ocupacao_pct",
        "2026-01;00000001000100;Hotel Ipê;24;58,5",
        "2026-02;00000002000100;Pousada;12;12,345",
    ]


@pytest.mark.parametrize("ultima_celula", ["XFD2", "IW2", "B50002", "CV10001"])
def test_xlsx_excessivo_e_recusado_antes_de_materializar_celulas(
    api_uploads, monkeypatch, ultima_celula
):
    client, engine, headers, storage = api_uploads
    livro = Workbook()
    livro.active.append(["periodo", "visitantes"])
    livro.active.append(["2026-01", 10])
    livro.active[ultima_celula].number_format = "0.00"
    arquivo = BytesIO()
    livro.save(arquivo)
    leituras = []

    def nao_materializar(*args, **kwargs):
        leituras.append(kwargs)
        raise AssertionError("Dimensões devem ser verificadas antes da leitura")

    monkeypatch.setattr(ReadOnlyWorksheet, "iter_rows", nao_materializar)
    resposta = enviar(client, headers["admin"], arquivo.getvalue(), "fluxo", "f.xlsx")
    assert resposta.status_code == 422
    assert "excede" in resposta.json()["detail"]
    assert not leituras
    assert not storage.objetos
    with Session(engine) as db:
        assert db.scalar(select(Upload)) is None
        assert db.scalar(select(Auditoria)) is None


def test_xlsx_retem_apenas_o_layout_e_preserva_numeracao_e_formatos(api_uploads, monkeypatch):
    client, _, headers, storage = api_uploads
    livro = Workbook()
    folha = livro.active
    folha.append(["Ocupacao_pct", "Leitos", "Estabelecimento", "CNPJ", "Periodo"])
    folha["Z1"] = "ignorada"
    folha.append([0.585, 24, "Hotel", 1000100, datetime(2026, 1, 1)])
    folha["A2"].number_format = "0.0%"
    folha.append([None] * 5)
    folha.append([40, -1, "Pousada", "00000002000100", "2026-02"])
    arquivo = BytesIO()
    livro.save(arquivo)
    iter_rows = ReadOnlyWorksheet.iter_rows
    leituras = []

    def registrar_leitura(self, **kwargs):
        leituras.append(kwargs)
        return iter_rows(self, **kwargs)

    monkeypatch.setattr(ReadOnlyWorksheet, "iter_rows", registrar_leitura)
    resposta = enviar(client, headers["admin"], arquivo.getvalue(), nome="h.xlsx")
    assert resposta.status_code == 201, resposta.text
    assert resposta.json()["linhas_aceitas"] == 1
    assert resposta.json()["rejeicoes"] == [{"linha": 4, "motivo": 'leitos inválido: "-1"'}]
    assert leituras[0]["max_row"] == 1
    assert leituras[1]["min_row"] == 2
    assert leituras[1]["max_col"] == 26
    (gravado,) = storage.objetos.values()
    assert gravado.decode("utf-8").splitlines() == [
        "periodo;cnpj;estabelecimento;leitos;ocupacao_pct",
        "2026-01;00000001000100;Hotel;24;58,5",
        "2026-02;00000002000100;Pousada;-1;40",
    ]
    assert all(
        len(linha.valores) == 5
        for linha in planilhas._ler_xlsx(arquivo.getvalue(), "hospedagem")
    )


@pytest.mark.parametrize("posicao_extra", [0, 1, 2])
@pytest.mark.parametrize("conteudo_extra", ["corrigir", 0, False])
def test_xlsx_com_dados_so_fora_do_layout_tem_a_mesma_rejeicao_do_csv(
    api_uploads, posicao_extra, conteudo_extra
):
    client, _, headers, storage = api_uploads
    linhas = [
        ["periodo", "visitantes"], ["2026-01", 10], [None, None],
        [None, None], [None, None], ["2026-02", 20],
    ]
    extras = ["observacao", None, None, conteudo_extra, " \t ", None]
    for linha, extra in zip(linhas, extras, strict=True):
        linha.insert(posicao_extra, extra)
    livro = Workbook()
    for linha in linhas:
        livro.active.append(linha)
    arquivo = BytesIO()
    livro.save(arquivo)
    resposta = enviar(client, headers["admin"], arquivo.getvalue(), "fluxo", "f.xlsx")
    assert resposta.status_code == 201, resposta.text
    assert resposta.json()["linhas_aceitas"] == 2
    assert resposta.json()["linhas_rejeitadas"] == 1
    assert resposta.json()["rejeicoes"] == [{"linha": 4, "motivo": "periodo vazio ou ausente"}]
    conteudo_csv = "\n".join(";".join("" if c is None else str(c) for c in linha) for linha in linhas)
    resultado_csv = planilhas.processar("fluxo", "f.csv", conteudo_csv.encode("utf-8"))
    (gravado,) = storage.objetos.values()
    assert gravado == resultado_csv.csv == b"periodo;visitantes\n2026-01;10\n;\n2026-02;20\n"
    assert resultado_csv.rejeicoes == [(4, "periodo vazio ou ausente")]


@pytest.mark.parametrize(
    ("cabecalho", "trecho"),
    [(["periodo", "periodo", "visitantes"], "repetidas"), (["periodo"], "visitantes")],
)
def test_xlsx_valida_cabecalho_antes_de_ler_dados(api_uploads, monkeypatch, cabecalho, trecho):
    client, _, headers, storage = api_uploads
    livro = Workbook()
    livro.active.append(cabecalho)
    livro.active.append(["2026-01", 10])
    arquivo = BytesIO()
    livro.save(arquivo)
    iter_rows = ReadOnlyWorksheet.iter_rows
    leituras = []

    def registrar_leitura(self, **kwargs):
        leituras.append(kwargs)
        return iter_rows(self, **kwargs)

    monkeypatch.setattr(ReadOnlyWorksheet, "iter_rows", registrar_leitura)
    resposta = enviar(client, headers["admin"], arquivo.getvalue(), "fluxo", "f.xlsx")
    assert resposta.status_code == 422
    assert trecho in resposta.json()["detail"]
    assert len(leituras) == 1 and leituras[0]["max_row"] == 1
    assert not storage.objetos


def test_xlsx_aceita_dimensoes_no_limite(monkeypatch):
    monkeypatch.setattr(planilhas, "MAX_LINHAS", 2)
    monkeypatch.setattr(planilhas, "MAX_CELULAS", 3 * planilhas.MAX_COLUNAS)
    livro = Workbook()
    livro.active.append(["periodo", "visitantes"])
    livro.active.append(["2026-01", 10])
    livro.active.append(["2026-02", 20])
    livro.active.cell(3, planilhas.MAX_COLUNAS).number_format = "0.00"
    arquivo = BytesIO()
    livro.save(arquivo)
    resultado = planilhas.processar("fluxo", "f.xlsx", arquivo.getvalue())
    assert resultado.linhas_aceitas == 2
    assert resultado.csv == b"periodo;visitantes\n2026-01;10\n2026-02;20\n"


@pytest.mark.parametrize(("limite", "valor"), [("MAX_LINHAS", 2), ("MAX_CELULAS", 6)])
def test_xlsx_sem_altura_declarada_tambem_respeita_limites(monkeypatch, limite, valor):
    monkeypatch.setattr(ReadOnlyWorksheet, "max_row", None)
    monkeypatch.setattr(planilhas, limite, valor)
    livro = Workbook()
    livro.active.append(["periodo", "visitantes"])
    livro.active.append(["2026-01", 10])
    livro.active.append(["2026-02", 20])
    arquivo = BytesIO()
    livro.save(arquivo)
    assert planilhas.processar("fluxo", "f.xlsx", arquivo.getvalue()).linhas_aceitas == 2
    livro.active.append(["2026-03", 30])
    arquivo = BytesIO()
    livro.save(arquivo)
    with pytest.raises(planilhas.PlanilhaInvalida, match="excede"):
        planilhas.processar("fluxo", "f.xlsx", arquivo.getvalue())


def test_mesmo_arquivo_reenviado_e_recusado_sem_nova_gravacao(api_uploads):
    client, engine, headers, storage = api_uploads
    assert enviar(client, headers["admin"], HOSPEDAGEM).status_code == 201
    resposta = enviar(client, headers["editor"], HOSPEDAGEM, nome="outro-nome.csv")
    assert resposta.status_code == 409
    assert len(storage.objetos) == 1
    with Session(engine) as db:
        assert len(db.scalars(select(Upload)).all()) == 1


@pytest.mark.parametrize(
    ("tipo", "conteudo", "nome", "trecho"),
    [
        ("emprego", "periodo;cnae\n2025;5510801\n", "emprego.csv", "Colunas ausentes para emprego: vinculos"),
        ("fluxo", "periodo;visitantes\n2026-13;10\nabc;\n", "fluxo.csv", "Nenhuma linha válida"),
        ("fluxo", "periodo;visitantes\n", "fluxo.csv", "não tem linhas de dados"),
        ("fluxo", "periodo;periodo;visitantes\n2026-01;x;1\n", "fluxo.csv", "colunas repetidas"),
        ("fluxo", b"%PDF-1.7", "relatorio.pdf", "CSV ou XLSX"),
        ("fluxo", b"PK\x03\x04corrompido", "fluxo.xlsx", "XLSX"),
        ("fluxo", b"\x81\x8d\x8f\x90\x9d", "fluxo.csv", "Codificação"),
        (
            "fluxo", 'periodo;visitantes\n2026-01;10\n2026-02;"20\n2026-03;30\n',
            "fluxo.csv", "CSV malformado",
        ),
        (
            "fluxo", 'periodo,visitantes\n2026-01,10\n2026-02,"20\n2026-03,30\n',
            "fluxo.csv", "CSV malformado",
        ),
        (
            "fluxo", 'periodo;visitantes\n2026-01;10\n2026-02;"20"x\n',
            "fluxo.csv", "CSV malformado",
        ),
    ],
)
def test_planilha_ilegivel_ou_fora_do_layout_nao_grava_nada(
    api_uploads, tipo, conteudo, nome, trecho
):
    client, engine, headers, storage = api_uploads
    resposta = enviar(client, headers["admin"], conteudo, tipo, nome)
    assert resposta.status_code == 422
    assert trecho in resposta.json()["detail"]
    assert not storage.objetos
    with Session(engine) as db:
        assert db.scalar(select(Upload)) is None
        assert db.scalar(select(Auditoria)) is None


def test_tipo_de_dado_desconhecido_e_recusado(api_uploads):
    client, _, headers, storage = api_uploads
    assert enviar(client, headers["admin"], HOSPEDAGEM, tipo="hospedes").status_code == 422
    assert not storage.objetos


def test_limite_de_tamanho(api_uploads, monkeypatch):
    client, _, headers, storage = api_uploads
    monkeypatch.setattr(settings, "upload_max_bytes", 32)
    assert enviar(client, headers["admin"], HOSPEDAGEM).status_code == 413
    assert not storage.objetos


def test_sem_sessao_ou_sem_papel_nao_recebe_nem_lista(api_uploads):
    client, _, headers, storage = api_uploads
    assert enviar(client, {}, HOSPEDAGEM).status_code == 401
    assert enviar(client, headers["leitor"], HOSPEDAGEM).status_code == 403
    assert client.get("/api/v1/admin/uploads").status_code == 401
    assert client.get("/api/v1/admin/uploads", headers=headers["leitor"]).status_code == 403
    assert not storage.objetos


def test_nome_enviado_nao_escapa_da_pasta_do_tipo(api_uploads):
    client, engine, headers, storage = api_uploads
    resposta = enviar(client, headers["admin"], HOSPEDAGEM, nome="..\\..\\../segredo final.csv")
    assert resposta.status_code == 201
    (caminho,) = storage.objetos
    assert caminho == f"landing/hospedagem/{resposta.json()['id']}__segredo-final.csv"
    with Session(engine) as db:
        assert db.get(Upload, resposta.json()["id"]).nome_arquivo == "segredo final.csv"


def test_falha_no_storage_desfaz_o_registro_sem_expor_a_chave(api_uploads):
    client, engine, headers, storage = api_uploads
    storage.falhar_envio = True
    resposta = enviar(client, headers["admin"], HOSPEDAGEM)
    assert resposta.status_code == 502
    assert settings.supabase_service_role_key not in resposta.text
    with Session(engine) as db:
        assert db.scalar(select(Upload)) is None


def test_falha_na_auditoria_remove_a_planilha_da_landing(api_uploads):
    client, engine, headers, storage = api_uploads

    def falhar(sessao, *_):
        if any(isinstance(item, Auditoria) for item in sessao.new):
            raise SQLAlchemyError("falha simulada")

    event.listen(Session, "before_flush", falhar)
    try:
        assert enviar(client, headers["admin"], HOSPEDAGEM).status_code == 503
    finally:
        event.remove(Session, "before_flush", falhar)
    assert not storage.objetos
    assert any(chamada[0] == "DELETE" for chamada in storage.chamadas)
    with Session(engine) as db:
        assert db.scalar(select(Upload)) is None


def test_listagem_do_mais_recente_ao_mais_antigo_sem_rejeicoes(api_uploads):
    client, _, headers, _ = api_uploads
    primeiro = enviar(client, headers["admin"], HOSPEDAGEM).json()
    segundo = enviar(client, headers["editor"], "periodo;visitantes\n2026-01;10\n", "fluxo", "f.csv").json()
    resposta = client.get("/api/v1/admin/uploads", headers=headers["editor"])
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"
    lista = resposta.json()
    assert [item["id"] for item in lista] == [segundo["id"], primeiro["id"]]
    assert set(lista[0]) == {
        "id", "nome_arquivo", "tipo_dado", "status", "linhas_aceitas", "linhas_rejeitadas", "enviado_em", "execucao_ativa",
    }


@pytest.mark.parametrize(
    ("campo", "valor", "valido"),
    [
        # numero_br / inteiro_br
        ("leitos", "4.200", True),
        ("leitos", "1.234,0", True),
        ("leitos", "12,5", False),
        ("leitos", "-1", False),
        ("leitos", "1_000", False),
        ("leitos", "3000000000", False),
        ("ocupacao_pct", "61.5", True),
        ("ocupacao_pct", "100,0", True),
        ("ocupacao_pct", "100,1", False),
        ("ocupacao_pct", "nan", False),
        # periodo_para_data
        ("periodo", "2025-01", True),
        ("periodo", "2025/1", True),
        ("periodo", "01/2025", True),
        ("periodo", "2025", True),
        ("periodo", "jan/2025", False),
        ("periodo", "2025-13", False),
        # so_digitos
        ("cnpj", "00.000.001/0001-00", True),
        ("cnpj", "0000000100010", False),
    ],
)
def test_regras_espelham_as_conversoes_do_silver(campo, valor, valido):
    regra = dict(planilhas.LAYOUTS["hospedagem"])[campo]
    assert regra(valor) is valido


@pytest.mark.parametrize(("cnae", "valido"), [("55", True), ("5510-8/01", True), ("5", False), ("55108011", False)])
def test_cnae_aceita_de_2_a_7_digitos(cnae, valido):
    for tipo in ("emprego", "empresas"):
        assert dict(planilhas.LAYOUTS[tipo])["cnae"](cnae) is valido


def test_colunas_vazias_sobrando_no_fim_sao_ignoradas(api_uploads):
    """O Excel exporta "a;b;;" quando sobra formatação à direita dos dados."""
    client, _, headers, storage = api_uploads
    csv = "periodo;visitantes;;\n2026-01;100;;\n"
    assert enviar(client, headers["admin"], csv, "fluxo", "f.csv").status_code == 201
    livro = Workbook()
    livro.active.append(["periodo", "visitantes", None, None])
    livro.active.append(["2026-02", 120, None, None])
    arquivo = BytesIO()
    livro.save(arquivo)
    resposta = enviar(client, headers["admin"], arquivo.getvalue(), "fluxo", "f.xlsx")
    assert resposta.status_code == 201, resposta.text
    assert sorted(o.decode("utf-8") for o in storage.objetos.values()) == [
        "periodo;visitantes\n2026-01;100\n",
        "periodo;visitantes\n2026-02;120\n",
    ]


def test_porcentagem_do_excel_vira_o_numero_exibido(api_uploads):
    """58,5% digitado no Excel é guardado como 0,585; publicar 0,585 seria um dado errado."""
    client, _, headers, storage = api_uploads
    livro = Workbook()
    folha = livro.active
    folha.append(["periodo", "cnpj", "estabelecimento", "leitos", "ocupacao_pct"])
    folha.append(["2026-01", "00000001000100", "Hotel", 20, 0.585])
    folha.append(["2026-01", "00000002000100", "Pousada", 10, 1.2])
    folha["E2"].number_format = "0.0%"
    folha["E3"].number_format = "0%"
    arquivo = BytesIO()
    livro.save(arquivo)
    resposta = enviar(client, headers["admin"], arquivo.getvalue(), nome="h.xlsx")
    assert resposta.status_code == 201, resposta.text
    # 120% fica fora do intervalo do silver e volta como rejeitada, com o valor exibido.
    assert resposta.json()["rejeicoes"] == [{"linha": 3, "motivo": 'ocupacao_pct inválido: "120"'}]
    (gravado,) = storage.objetos.values()
    assert gravado.decode("utf-8").splitlines()[1] == "2026-01;00000001000100;Hotel;20;58,5"
