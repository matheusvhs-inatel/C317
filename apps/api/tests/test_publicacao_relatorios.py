"""Upload → publisher → consulta/download usando Postgres TLS local e Storage HTTP simulado.

Só roda com TEST_DATABASE_URL apontando ao banco descartável do Compose de relatórios.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from secrets import token_urlsafe
from urllib.request import urlopen

import psycopg
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from config import settings

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "data" / "publish"))
import execucoes  # noqa: E402
import publicar  # noqa: E402


def test_upload_parcial_com_nulo_persiste_motivos_em_jsonb(api_pg):
    client, dsn, headers, _ = api_pg
    resposta = client.post(
        "/api/v1/admin/uploads",
        headers=headers,
        data={"tipo_dado": "fluxo"},
        files={"arquivo": ("fluxo.csv", b"periodo;visitantes\n2026-01;10\n2026-02;erro\x00\n")},
    )
    assert resposta.status_code == 201, resposta.text
    corpo = resposta.json()
    assert (corpo["linhas_aceitas"], corpo["linhas_rejeitadas"]) == (1, 1)
    assert corpo["rejeicoes"] == [{"linha": 3, "motivo": r'visitantes inválido: "erro\u0000"'}]
    with psycopg.connect(dsn) as db:
        detalhe = db.execute(
            "SELECT detalhe FROM app.auditoria WHERE entidade = 'upload' AND acao = 'recebeu'"
        ).fetchone()[0]
        assert detalhe["rejeicoes"] == corpo["rejeicoes"]
    consulta = client.get(
        f"/api/v1/admin/uploads/{corpo['id']}/validacao", headers=headers
    )
    assert consulta.status_code == 200
    assert consulta.json()["rejeicoes"] == corpo["rejeicoes"]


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

def criar_upload(dsn, status="em_revisao", sufixo=""):
    with psycopg.connect(dsn) as db:
        return db.execute(
            """INSERT INTO app.upload
               (usuario_id, nome_arquivo, caminho_landing, hash_sha256, tipo_dado, status)
               SELECT id, 'ocupacao.csv', 'landing/hospedagem/1__ocupacao.csv',
                      'hash-' || %(sufixo)s, 'hospedagem', %(status)s
               FROM app.usuario ORDER BY id LIMIT 1 RETURNING id""",
            {"sufixo": sufixo or token_urlsafe(6), "status": status},
        ).fetchone()[0]


def criar_execucao(dsn, upload_id=None, status="executando", run_id="90",
                   tentativa=1, iniciado_em="now()", finalizado_em="null"):
    with psycopg.connect(dsn) as db:
        return db.execute(
            f"""INSERT INTO app.execucao_pipeline
                (upload_id, run_id_gh, run_attempt, status, iniciado_em, finalizado_em, log_url)
                VALUES (%s, %s, %s, %s, {iniciado_em}, {finalizado_em},
                        'https://github.com/x/actions/runs/90') RETURNING id""",
            (upload_id, run_id, tentativa, status),
        ).fetchone()[0]


def test_listar_execucoes_exige_editor_e_filtra(api_pg):
    client, dsn, headers, _ = api_pg
    assert client.get("/api/v1/admin/execucoes").status_code == 401
    upload = criar_upload(dsn)
    criar_execucao(dsn, upload, "falha", "91", 1,
                   "'2026-01-02 00:00:00+00'", "'2026-01-02 00:05:00+00'")
    criar_execucao(dsn, upload, "sucesso", "92", 1,
                   "'2026-01-03 00:00:00+00'", "'2026-01-03 00:04:00+00'")
    criar_execucao(dsn, None, "executando", "93")
    resposta = client.get("/api/v1/admin/execucoes", headers=headers)
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"
    corpo = resposta.json()
    assert [item["run_id_gh"] for item in corpo] == ["93", "92", "91"]
    assert corpo[1]["run_attempt"] == 1 and corpo[1]["upload_id"] == upload
    filtro = client.get(
        "/api/v1/admin/execucoes", headers=headers,
        params={"status": "sucesso", "upload_id": upload},
    ).json()
    assert [item["run_id_gh"] for item in filtro] == ["92"]
    assert client.get(
        "/api/v1/admin/execucoes", headers=headers, params={"status": "invalido"}
    ).status_code == 422


def test_publisher_marca_sucesso_e_publica_upload_na_mesma_transacao(api_pg, gold):
    client, dsn, headers, _ = api_pg
    upload = criar_upload(dsn)
    execucao_id = execucoes.iniciar(
        dsn, "777", 1, upload, "https://github.com/x/actions/runs/777"
    )
    dados, versao = gold
    linhas = execucoes.Linhas(aceitas=4, rejeitadas=1, uploads={upload: (4, 1)})
    publicada = publicar.publicar(
        dsn, dados, versao, False, [upload], execucao_id, linhas)
    assert publicada
    with psycopg.connect(dsn) as db:
        registro = db.execute(
            """SELECT status, versao_publicada, linhas_aceitas, linhas_rejeitadas,
                      run_id_gh, finalizado_em IS NOT NULL
               FROM app.execucao_pipeline WHERE id = %s""",
            (execucao_id,),
        ).fetchone()
        assert registro == ("sucesso", publicada, 4, 1, "777", True)
        assert db.execute(
            "SELECT status, linhas_aceitas, linhas_rejeitadas FROM app.upload WHERE id = %s",
            (upload,),
        ).fetchone() == ("publicado", 4, 1)
        assert db.execute(
            "SELECT acao, entidade FROM app.auditoria ORDER BY id"
        ).fetchall() == [("publicou", "versao"), ("publicou", "upload")]
    item = client.get(
        "/api/v1/admin/execucoes", headers=headers, params={"status": "sucesso"}
    ).json()[0]
    assert item["id"] == execucao_id and item["versao_publicada"] == publicada
    assert item["log_resumo"] == "Publicação concluída"


def test_sem_mudanca_confirma_sucesso_mantendo_versao_e_upload(api_pg, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    primeira = publicar.publicar(dsn, dados, versao, False)
    upload = criar_upload(dsn)
    execucao_id = execucoes.iniciar(dsn, "778", 1, upload, "url")
    linhas = execucoes.Linhas(aceitas=2, uploads={upload: (2, 0)})
    assert publicar.publicar(dsn, dados, versao, False, [upload], execucao_id, linhas) is False
    with psycopg.connect(dsn) as db:
        assert db.execute(
            "SELECT status, versao_publicada, log_resumo FROM app.execucao_pipeline"
        ).fetchone() == (
            "sucesso", primeira, "Sem alterações; mantida a versão publicada"
        )
        assert db.execute("SELECT status FROM app.upload").fetchone()[0] == "publicado"


def test_falha_registra_execucao_sem_tocar_em_serving_nem_no_upload(api_pg, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    anterior = snapshot(dsn)
    upload = criar_upload(dsn)
    execucao_id = execucoes.iniciar(dsn, "779", 1, upload, "url")
    linhas = execucoes.Linhas(aceitas=1, rejeitadas=2, uploads={upload: (1, 2)})
    execucoes.falhar(dsn, execucao_id, "Falha nos testes de qualidade", linhas)
    with psycopg.connect(dsn) as db:
        assert db.execute(
            """SELECT status, linhas_aceitas, linhas_rejeitadas,
                      versao_publicada, finalizado_em IS NOT NULL
               FROM app.execucao_pipeline""",
        ).fetchone() == ("falha", 1, 2, None, True)
        assert db.execute("SELECT status, linhas_rejeitadas FROM app.upload").fetchone() == (
            "em_revisao", 2
        )
    assert snapshot(dsn) == anterior
    # Um callback tardio ou duplicado não rebaixa uma execução encerrada.
    execucoes.falhar(dsn, execucao_id, "outro erro")
    with psycopg.connect(dsn) as db:
        assert db.execute(
            "SELECT status, log_resumo FROM app.execucao_pipeline"
        ).fetchone() == ("falha", "Falha nos testes de qualidade")


def test_iniciar_reutiliza_registro_enfileirado_e_e_idempotente(api_pg):
    _, dsn, _, _ = api_pg
    upload = criar_upload(dsn)
    enfileirada = criar_execucao(dsn, upload, "enfileirado", None, 1)
    assert execucoes.iniciar(dsn, "800", 1, upload, "url") == enfileirada
    assert execucoes.iniciar(dsn, "800", 1, upload, "url") == enfileirada
    with psycopg.connect(dsn) as db:
        assert db.execute(
            "SELECT status, run_id_gh, run_attempt FROM app.execucao_pipeline"
        ).fetchone() == ("executando", "800", 1)
    with pytest.raises(RuntimeError):
        execucoes.iniciar(dsn, "801", 1, criar_upload(dsn, "rejeitado"), "url")


def test_execucao_sem_upload_valido_nao_publica(api_pg, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    anterior = snapshot(dsn)
    upload = criar_upload(dsn)
    execucao_id = execucoes.iniciar(dsn, "802", 1, upload, "url")
    # Outro upload deu as linhas da execução: a publicação é bloqueada e serving intacto.
    linhas = execucoes.Linhas(aceitas=5, uploads={criar_upload(dsn): (5, 0)})
    with pytest.raises(RuntimeError, match="sem linhas aceitas"):
        publicar.publicar(dsn, dados, versao, False, [], execucao_id, linhas)
    with psycopg.connect(dsn) as db:
        assert db.execute(
            "SELECT status FROM app.execucao_pipeline"
        ).fetchone() == ("executando",)
        assert db.execute("SELECT status FROM app.upload WHERE id=%s", (upload,)).fetchone() == (
            "em_revisao",
        )
    assert snapshot(dsn) == anterior


def test_execucao_do_cron_publica_todos_os_uploads_em_revisao_da_landing(api_pg, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    novo = criar_upload(dsn)
    ja_publicado = criar_upload(dsn, "publicado")
    fora_da_landing = criar_upload(dsn)
    execucao_id = execucoes.iniciar(dsn, "900", 1, None, "url")
    linhas = execucoes.Linhas(
        aceitas=6, rejeitadas=1, uploads={novo: (4, 1), ja_publicado: (2, 0)}
    )
    assert publicar.publicar(
        dsn, dados, versao, False, sorted(linhas.uploads), execucao_id, linhas)
    with psycopg.connect(dsn) as db:
        esperado = {novo: ("publicado", 4, 1), ja_publicado: ("publicado", 0, 0),
                    fora_da_landing: ("em_revisao", 0, 0)}
        for upload_id, resultado in esperado.items():
            assert db.execute(
                "SELECT status, linhas_aceitas, linhas_rejeitadas FROM app.upload WHERE id = %s",
                (upload_id,),
            ).fetchone() == resultado
        # Só o upload em revisão gera auditoria própria; o já publicado não duplica.
        assert db.execute(
            "SELECT entidade, entidade_id FROM app.auditoria ORDER BY id"
        ).fetchall() == [("versao", str(snapshot(dsn)["versao"][-1][0])), ("upload", str(novo))]
        assert db.execute(
            "SELECT status, log_resumo FROM app.execucao_pipeline"
        ).fetchone() == ("sucesso", "Publicação concluída")


def test_upload_totalmente_rejeitado_no_cron_permanece_em_revisao(api_pg, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    valido = criar_upload(dsn)
    so_rejeitado = criar_upload(dsn)
    execucao_id = execucoes.iniciar(dsn, "901", 1, None, "url")
    linhas = execucoes.Linhas(
        aceitas=3, rejeitadas=2, uploads={valido: (3, 0), so_rejeitado: (0, 2)}
    )
    assert publicar.publicar(
        dsn, dados, versao, False, sorted(linhas.uploads), execucao_id, linhas)
    with psycopg.connect(dsn) as db:
        assert db.execute(
            "SELECT status, linhas_aceitas FROM app.upload WHERE id = %s", (valido,)
        ).fetchone() == ("publicado", 3)
        assert db.execute(
            "SELECT status, linhas_rejeitadas FROM app.upload WHERE id = %s",
            (so_rejeitado,),
        ).fetchone() == ("em_revisao", 2)
        # versao + upload válido; o rejeitado só recebe contagens.
        assert db.execute(
            "SELECT count(*) FROM app.auditoria"
        ).fetchone() == (2,)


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


def test_upload_sem_contribuicao_para_indicadores_nao_publica(api_pg, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    contribuinte = criar_upload(dsn)
    fora_do_setor = criar_upload(dsn)
    execucao_id = execucoes.iniciar(dsn, "910", 1, None, "url")
    linhas = execucoes.Linhas(
        aceitas=5, rejeitadas=1, uploads={contribuinte: (3, 0), fora_do_setor: (2, 1)}
    )
    # fora_do_setor tem linhas aceitas, mas nenhuma entrou nos indicadores (ler_uploads).
    assert publicar.publicar(
        dsn, dados, versao, False, [contribuinte], execucao_id, linhas)
    with psycopg.connect(dsn) as db:
        assert db.execute(
            "SELECT status FROM app.upload WHERE id = %s", (contribuinte,)
        ).fetchone() == ("publicado",)
        assert db.execute(
            "SELECT status, linhas_aceitas, linhas_rejeitadas FROM app.upload WHERE id = %s",
            (fora_do_setor,),
        ).fetchone() == ("em_revisao", 2, 1)
        assert db.execute(
            "SELECT count(*) FROM app.auditoria WHERE entidade = 'upload'"
        ).fetchone() == (1,)
        assert db.execute(
            "SELECT status FROM app.execucao_pipeline WHERE id = %s", (execucao_id,)
        ).fetchone() == ("sucesso",)


def test_dispatch_de_upload_sem_contribuicao_marca_falha(api_pg, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    upload = criar_upload(dsn)
    execucao_id = execucoes.iniciar(dsn, "911", 1, upload, "url")
    linhas = execucoes.Linhas(aceitas=2, uploads={upload: (2, 0)})
    assert publicar.publicar(dsn, dados, versao, False, [], execucao_id, linhas)
    with psycopg.connect(dsn) as db:
        assert db.execute(
            "SELECT status, log_resumo FROM app.execucao_pipeline WHERE id = %s",
            (execucao_id,),
        ).fetchone() == (
            "falha",
            "Upload não contribuiu para os indicadores; permanece em revisão",
        )
        assert db.execute(
            "SELECT status, linhas_aceitas FROM app.upload WHERE id = %s", (upload,)
        ).fetchone() == ("em_revisao", 2)


def test_cron_fecha_solicitacao_enfileirada_do_upload_publicado(api_pg, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    upload = criar_upload(dsn)
    pendente = criar_execucao(dsn, upload, "enfileirado", None, 1)
    execucao_id = execucoes.iniciar(dsn, "912", 1, None, "url")
    linhas = execucoes.Linhas(aceitas=3, uploads={upload: (3, 0)})
    publicada = publicar.publicar(dsn, dados, versao, False, [upload], execucao_id, linhas)
    assert publicada
    with psycopg.connect(dsn) as db:
        assert db.execute(
            """SELECT status, versao_publicada, log_resumo, finalizado_em IS NOT NULL
               FROM app.execucao_pipeline WHERE id = %s""",
            (pendente,),
        ).fetchone() == (
            "sucesso", publicada, f"Publicado pela execução {execucao_id}", True,
        )
        # Só a solicitação enfileirada fecha; a execução do cron segue seu próprio fluxo.
        assert db.execute(
            "SELECT status FROM app.execucao_pipeline WHERE id = %s", (execucao_id,)
        ).fetchone() == ("sucesso",)


def test_dispatch_depois_do_cron_nao_cria_segunda_execucao(api_pg, gold):
    _, dsn, _, _ = api_pg
    dados, versao = gold
    upload = criar_upload(dsn)
    pendente = criar_execucao(dsn, upload, "enfileirado", None, 1)
    # O cron publica o upload e atende a solicitação antes do dispatch começar.
    cron_id = execucoes.iniciar(dsn, "913", 1, None, "url")
    linhas = execucoes.Linhas(aceitas=3, uploads={upload: (3, 0)})
    assert publicar.publicar(dsn, dados, versao, False, [upload], cron_id, linhas)
    # O dispatch chega depois: reconhece o pedido já atendido e não executa de novo.
    assert execucoes.iniciar(dsn, "914", 1, upload, "url") is None
    with psycopg.connect(dsn) as db:
        assert db.execute(
            "SELECT count(*) FROM app.execucao_pipeline WHERE upload_id = %s", (upload,)
        ).fetchone() == (1,)
        assert db.execute(
            "SELECT status FROM app.execucao_pipeline WHERE id = %s", (pendente,)
        ).fetchone() == ("sucesso",)


def test_retirada_pdf_pelo_painel_preserva_origem_e_atualiza_portal(
    api_pg, pdf_valido, gold, monkeypatch
):
    from services import github_actions

    client, dsn, headers, storage = api_pg
    chamadas = []
    monkeypatch.setattr(github_actions, "disparar", chamadas.append)
    dados, versao = gold
    recebido = enviar(api_pg, pdf_valido)
    assert recebido.status_code == 201
    item_id = recebido.json()["id"]
    assert client.post("/api/v1/admin/auditoria/publicar", headers=headers).status_code == 202
    publicar.publicar(dsn, dados, versao, False)
    assert len(client.get("/api/v1/relatorios").json()) == 1
    resposta = client.post(
        f"/api/v1/admin/auditoria/relatorio/{item_id}/retirar", headers=headers
    )
    assert resposta.status_code == 202, resposta.text
    # A solicitação não modifica serving; só a promoção do publisher retira o PDF.
    assert len(client.get("/api/v1/relatorios").json()) == 1
    assert publicar.publicar(dsn, dados, versao, False)
    assert client.get("/api/v1/relatorios").json() == []
    assert client.get(f"/api/v1/relatorios/{item_id}/download").status_code == 404
    with psycopg.connect(dsn) as db:
        caminho = db.execute("SELECT url_pdf FROM app.relatorio WHERE id = %s", (item_id,)).fetchone()[0]
        assert caminho in storage.objetos
        assert db.execute("SELECT count(*) FROM app.auditoria WHERE acao = 'retirou'").fetchone()[0] == 1
    assert chamadas == [None, None]
    assert publicar.publicar(dsn, dados, versao, False) is False


def test_retirada_planilha_filtra_landing_usando_postgres(api_pg, monkeypatch, tmp_path):
    import montar_landing
    from services import github_actions

    client, dsn, headers, _ = api_pg
    monkeypatch.setattr(github_actions, "disparar", lambda _: None)
    resposta = client.post(
        "/api/v1/admin/uploads", headers=headers, data={"tipo_dado": "fluxo"},
        files={"arquivo": ("fluxo.csv", b"periodo;visitantes\n2026-01;10\n")},
    )
    assert resposta.status_code == 201
    item_id = resposta.json()["id"]
    with psycopg.connect(dsn) as db:
        db.execute("UPDATE app.upload SET status='publicado' WHERE id=%s", (item_id,))
    resposta = client.post(f"/api/v1/admin/auditoria/upload/{item_id}/retirar", headers=headers)
    assert resposta.status_code == 202, resposta.text
    monkeypatch.setenv("DATABASE_URL", dsn)
    assert str(item_id) in montar_landing.ler_retirados()
    monkeypatch.setattr(montar_landing, "_listar", lambda *args: [
        {"id": "arquivo", "name": f"{item_id}__fluxo.csv"}
    ])
    monkeypatch.setattr(montar_landing, "_storage", lambda *args: pytest.fail("Tentou baixar planilha retirada"))
    assert montar_landing.baixar_uploads(tmp_path) == 0
    with psycopg.connect(dsn) as db:
        assert db.execute("SELECT status FROM app.upload WHERE id=%s", (item_id,)).fetchone()[0] == "publicado"
