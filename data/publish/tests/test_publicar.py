"""Procedência da auditoria: só uploads com linhas que alimentam o gold."""

import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import publicar  # noqa: E402


@pytest.fixture
def silver(tmp_path):
    caminho = tmp_path / "observatorio.duckdb"
    with duckdb.connect(str(caminho)) as db:
        db.execute("CREATE SCHEMA silver")
        for tabela in ("hospedagem", "fluxo"):
            db.execute(f"CREATE TABLE silver.silver_{tabela} (_upload_id BIGINT)")
        for tabela in ("emprego", "empresas"):
            db.execute(
                f"CREATE TABLE silver.silver_{tabela} (_upload_id BIGINT, setor VARCHAR)"
            )
    return caminho


@pytest.mark.parametrize("tabela", ["emprego", "empresas"])
def test_ler_uploads_exclui_planilha_apenas_com_cnae_fora_do_turismo(silver, tabela):
    with duckdb.connect(str(silver)) as db:
        db.execute(f"INSERT INTO silver.silver_{tabela} VALUES (42, NULL)")
        db.execute("INSERT INTO silver.silver_fluxo VALUES (7)")

    assert publicar.ler_uploads(silver) == [7]


@pytest.mark.parametrize("tabela", ["emprego", "empresas"])
def test_ler_uploads_inclui_planilha_com_alguma_contribuicao_turistica(silver, tabela):
    with duckdb.connect(str(silver)) as db:
        db.execute(
            f"INSERT INTO silver.silver_{tabela} VALUES (42, NULL), (42, 'hospedagem')"
        )

    assert publicar.ler_uploads(silver) == [42]


def test_ler_uploads_ordena_sem_repetir_uploads_e_ignora_historicos(silver):
    with duckdb.connect(str(silver)) as db:
        db.execute("INSERT INTO silver.silver_hospedagem VALUES (9), (9), (NULL)")
        db.execute("INSERT INTO silver.silver_fluxo VALUES (7), (NULL)")
        db.execute("INSERT INTO silver.silver_emprego VALUES (9, 'hospedagem')")
        db.execute("INSERT INTO silver.silver_empresas VALUES (3, 'alimentacao')")

    assert publicar.ler_uploads(silver) == [3, 7, 9]


def test_ler_uploads_sem_dados(silver):
    assert publicar.ler_uploads(silver) == []
