"""Publicação real e falhas controladas em banco exclusivo de cada cenário (#41)."""

import sys
from pathlib import Path

import psycopg
import pytest
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import execucoes  # noqa: E402
import publicar  # noqa: E402


def snapshot(dsn, include_app=False):
    tables = ["serving." + table for table in
              ("indicador", "serie", "resumo_card", "relatorio", "versao")]
    if include_app:
        tables += ["app." + table for table in ("auditoria", "upload", "execucao_pipeline", "relatorio")]
    with psycopg.connect(dsn) as db:
        return {table: db.execute(sql.SQL("SELECT * FROM {} ORDER BY 1, 2, 3").format(
            sql.Identifier(*table.split(".")))).fetchall() for table in tables}


@pytest.fixture
def published(pipeline_database, dbt_project):
    dsn = pipeline_database
    data, version = publicar.ler_gold(dbt_project.database)
    published_version = publicar.publicar(dsn, data, version, False, publicar.ler_uploads(dbt_project.database))
    assert published_version
    state = snapshot(dsn)
    assert all(state.values()), "A versão anterior precisa ter dados nas cinco tabelas"
    return dsn, dbt_project, data, version


def test_publicacao_valida_e_reexecucao_sem_mudanca(published):
    dsn, project, data, version = published
    previous = snapshot(dsn, include_app=True)
    with psycopg.connect(dsn) as db:
        assert db.execute("SELECT count(*) FROM serving.serie").fetchone()[0] == len(data["serie"][1])
        assert db.execute("SELECT titulo FROM serving.relatorio").fetchone() == ("Relatório anterior",)
    assert publicar.publicar(dsn, data, version, False, publicar.ler_uploads(project.database)) is False
    assert snapshot(dsn, include_app=True) == previous


def test_csv_ilegivel_falha_sem_promover_nova_versao(published):
    dsn, project, _, _ = published
    previous = snapshot(dsn, include_app=True)
    # Encoding inválido é erro de leitura; valores inválidos continuam sendo quarentena.
    (project.path / "landing/fluxo/99__ilegivel.csv").write_bytes(
        b"periodo,visitantes\n2026-01,\xff\n"
    )
    execution = execucoes.iniciar(dsn, "41", 1, None, "https://example.org/run-ficticio")
    result = project.run("build")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "bronze_fluxo" in result.stdout
    execucoes.falhar(dsn, execution, "Falha nos modelos/testes de qualidade do dbt; serving preservado")
    after = snapshot(dsn, include_app=True)
    for table in previous:
        if table != "app.execucao_pipeline":
            assert after[table] == previous[table], table
    with psycopg.connect(dsn) as db:
        assert db.execute("""SELECT status, versao_publicada, finalizado_em IS NOT NULL
            FROM app.execucao_pipeline WHERE id = %s""", (execution,)).fetchone() == ("falha", None, True)


@pytest.mark.parametrize("stage", ["serie", "resumo_card", "relatorio", "auditoria", "execucao_pipeline", "upload"])
def test_falha_durante_publicacao_reverte_dados_e_status(published, stage):
    dsn, project, data, version = published
    execution = execucoes.iniciar(dsn, "42", 1, 42, "https://example.org/run-ficticio")
    counts = execucoes.contar_linhas(project.database)
    assert counts.uploads[42][0] > 0
    with psycopg.connect(dsn) as db:
        db.execute("UPDATE app.relatorio SET titulo = 'Relatório candidato'")
        # Constraints só existem neste banco novo. NOT VALID permite manter a publicação anterior.
        rules = {
            "serie": ("serving.serie", "valor <> 999"),
            "resumo_card": ("serving.resumo_card", "valor_atual <> 999"),
            "relatorio": ("serving.relatorio", "titulo <> 'Relatório candidato'"),
            "auditoria": ("app.auditoria", "acao <> 'publicou'"),
            "execucao_pipeline": ("app.execucao_pipeline", "status <> 'sucesso'"),
            "upload": ("app.upload", "status <> 'publicado'"),
        }
        table, rule = rules[stage]
        db.execute(sql.SQL("ALTER TABLE {} ADD CONSTRAINT falha_simulada_41 CHECK ({}) NOT VALID").format(
            sql.Identifier(*table.split(".")), sql.SQL(rule)))
    # As cópias recebem conteúdo diferente antes de a falha ser provocada.
    columns, rows = data["indicador"]
    data["indicador"] = (columns, [(row[0], "Catálogo candidato", *row[2:]) for row in rows])
    columns, rows = data["serie"]
    data["serie"] = (columns, [(*row[:3], 999, *row[4:]) for row in rows])
    columns, rows = data["resumo_card"]
    data["resumo_card"] = (columns, [(row[0], 999, *row[2:]) for row in rows])
    previous = snapshot(dsn, include_app=True)
    with pytest.raises(psycopg.errors.CheckViolation) as failure:
        publicar.publicar(dsn, data, version, True, publicar.ler_uploads(project.database), execution, counts)
    assert failure.value.diag.constraint_name == "falha_simulada_41"
    assert failure.value.diag.table_name == stage
    assert snapshot(dsn, include_app=True) == previous

    # O callback de falha é separado: pode atualizar o acompanhamento, nunca serving.
    execucoes.falhar(dsn, execution, "Falha na materialização; transação revertida", counts)
    assert snapshot(dsn) == {table: rows for table, rows in previous.items() if table.startswith("serving.")}
    with psycopg.connect(dsn) as db:
        assert db.execute("SELECT status FROM app.upload WHERE id = 42").fetchone() == ("em_revisao",)
        assert db.execute("""SELECT status, versao_publicada FROM app.execucao_pipeline
            WHERE id = %s""", (execution,)).fetchone() == ("falha", None)
