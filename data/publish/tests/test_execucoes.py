"""Contagem e callback do pipeline sem Postgres nem dbt: DuckDB e sessão simulada (UC11)."""

import csv
import importlib
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
execucoes = importlib.import_module("execucoes")
publicar = importlib.import_module("publicar")


@pytest.fixture
def duckdb_validacao(tmp_path):
    duckdb = pytest.importorskip("duckdb")

    banco = tmp_path / "observatorio.duckdb"
    with duckdb.connect(str(banco)) as db:
        db.execute("create schema silver")
        for tipo, linhas in {
            "hospedagem": [
                (5, "ok", None), (5, "ruim", "periodo inválido"),
                (7, "ok", None), (None, "histórico", None),
            ],
            "emprego": [(5, "ok", None), (None, "histórico", "cnae inválido")],
            "empresas": [(None, "histórico", None)],
            "fluxo": [(5, "ok", None)],
        }.items():
            db.execute(f"""create table silver.val_{tipo} (
                _upload_id bigint, _arquivo varchar, _motivo varchar)""")
            db.executemany(
                f"insert into silver.val_{tipo} values (?, ?, ?)",
                [(upload, f"{nome}.csv", motivo) for upload, nome, motivo in linhas],
            )
        db.execute("""create view silver.silver_quarentena as
            select 'hospedagem' as tipo, _motivo as motivo, '' as registro,
                   _arquivo, '' as _hash, _upload_id, null as _ingerido_em
            from silver.val_hospedagem where _motivo is not null
            union all
            select 'emprego', _motivo, '', _arquivo, '', _upload_id, null
            from silver.val_emprego where _motivo is not null""")
    return banco


def test_contagem_separa_linhas_do_upload_dos_dados_historicos(duckdb_validacao):
    linhas = execucoes.contar_linhas(duckdb_validacao)
    assert linhas.aceitas == 6
    assert linhas.rejeitadas == 2
    assert linhas.uploads[5] == (3, 1)
    assert linhas.uploads[7] == (1, 0)
    assert None not in linhas.uploads


def test_upload_sem_linhas_aceitas_bloqueia_publicacao():
    cursor = Mock()
    cursor.fetchone.side_effect = [(5, "executando")]
    linhas = execucoes.Linhas(aceitas=3, rejeitadas=1, uploads={9: (3, 1)})
    with pytest.raises(RuntimeError, match="sem linhas aceitas"):
        execucoes.bloquear_execucao(cursor, 10, linhas)


def test_execucao_nao_iniciada_nao_confirma_sucesso():
    cursor = Mock()
    cursor.fetchone.side_effect = [(5, "falha")]
    with pytest.raises(RuntimeError, match="não está em processamento"):
        execucoes.bloquear_execucao(cursor, 10, execucoes.Linhas())


def test_quarentena_exportada_no_caminho_da_falha(duckdb_validacao, tmp_path):
    destino = tmp_path / "quarentena.csv"
    total = publicar.exportar_quarentena(duckdb_validacao, destino)
    assert total == 2
    with destino.open() as arquivo:
        linhas = list(csv.DictReader(arquivo))
    assert {linha["tipo"] for linha in linhas} == {"hospedagem", "emprego"}
