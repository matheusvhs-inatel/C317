"""Prova que os testes do gold aceitam os fixtures e detectam dados corrompidos."""

import json

import duckdb
import pytest


def failed_tests(project):
    target = project.path / "target"
    manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
    results = json.loads((target / "run_results.json").read_text(encoding="utf-8"))
    return {
        manifest["nodes"][item["unique_id"]]["name"]
        for item in results["results"] if item["status"] == "fail"
    }


def test_gold_aceita_fixtures_e_preserva_quarentena(built_project):
    results = json.loads((built_project.path / "target/run_results.json").read_text(encoding="utf-8"))
    assert all(item["status"] in ("success", "pass", "warn") for item in results["results"])
    with duckdb.connect(str(built_project.database), read_only=True) as db:
        assert db.sql("SELECT count(*) FROM silver.silver_quarentena").fetchone() == (6,)
        assert db.sql("SELECT count(*) > 0 FROM gold.pub_serie").fetchone() == (True,)


def test_gold_aceita_zero_e_ocupacao_nos_limites(dbt_project):
    with duckdb.connect(str(dbt_project.database)) as db:
        db.execute("""UPDATE gold.fct_hospedagem_mensal SET leitos = 0, leitos_ocupados = 0,
            ocupacao_pct = CASE WHEN month(periodo) = 1 THEN 0 ELSE 100 END""")
        db.execute("UPDATE gold.fct_emprego_setor SET vinculos = 0")
        db.execute("UPDATE gold.fct_empresas_setor SET empresas = 0")
        db.execute("UPDATE gold.fct_fluxo_visitantes SET visitantes = 0")
        db.execute("""UPDATE gold.pub_serie SET valor = CASE
            WHEN indicador_id = 'ocupacao_media' AND month(periodo) = 1 THEN 100 ELSE 0 END""")
        db.execute("UPDATE gold.pub_resumo_cards SET valor_atual = 0, variacao_pct = NULL")
    result = dbt_project.run("test", "--select", "path:models/gold")
    assert result.returncode == 0, result.stdout + result.stderr
    assert not failed_tests(dbt_project)


@pytest.mark.parametrize(("changes", "expected"), [
    (
        ["UPDATE gold.fct_hospedagem_mensal SET cnpj = 'inexistente', periodo = DATE '2099-01-01'",
         "UPDATE gold.fct_emprego_setor SET setor = 'inexistente', periodo = DATE '2099-01-01'",
         "UPDATE gold.fct_empresas_setor SET setor = 'inexistente', periodo = DATE '2099-01-01'",
         "UPDATE gold.fct_fluxo_visitantes SET periodo = DATE '2099-01-01'",
         "UPDATE gold.pub_serie SET periodo = DATE '2099-01-01'",
         "UPDATE gold.pub_resumo_cards SET periodo_ref = DATE '2099-01-01'"],
        ["relationships_fct_hospedagem_mensal_cnpj", "relationships_fct_hospedagem_mensal_periodo",
         "relationships_fct_emprego_setor_setor", "relationships_fct_emprego_setor_periodo",
         "relationships_fct_empresas_setor_setor", "relationships_fct_empresas_setor_periodo",
         "relationships_fct_fluxo_visitantes_periodo", "relationships_pub_serie_periodo",
         "relationships_pub_resumo_cards_periodo_ref"],
    ),
    (
        ["UPDATE gold.dim_periodo SET mes = 13",
         "UPDATE gold.fct_hospedagem_mensal SET leitos = -1, ocupacao_pct = 101, leitos_ocupados = -1",
         "UPDATE gold.fct_emprego_setor SET vinculos = -1",
         "UPDATE gold.fct_empresas_setor SET empresas = -1",
         "UPDATE gold.fct_fluxo_visitantes SET visitantes = -1",
         "UPDATE gold.pub_indicador SET periodicidade = 'semanal'",
         "UPDATE gold.pub_serie SET valor = CASE WHEN indicador_id = 'ocupacao_media' THEN 101 ELSE -1 END",
         "UPDATE gold.pub_resumo_cards SET valor_atual = -1"],
        ["intervalo_dim_periodo_mes_", "intervalo_fct_hospedagem_mensal_leitos_",
         "intervalo_fct_hospedagem_mensal_ocupacao_pct_",
         "intervalo_fct_hospedagem_mensal_leitos_ocupados_", "intervalo_fct_emprego_setor_vinculos_",
         "intervalo_fct_empresas_setor_empresas_", "intervalo_fct_fluxo_visitantes_visitantes_",
         "accepted_values_pub_indicador_periodicidade_", "intervalo_pub_serie_valor__0",
         "intervalo_pub_serie_valor__100__0",
         "intervalo_pub_resumo_cards_valor_atual_"],
    ),
    (
        ["UPDATE gold.fct_hospedagem_mensal SET cnpj = NULL, periodo = NULL, leitos = NULL, "
         "ocupacao_pct = NULL, leitos_ocupados = NULL",
         "UPDATE gold.fct_emprego_setor SET periodo = NULL, setor = NULL, vinculos = NULL",
         "UPDATE gold.fct_empresas_setor SET periodo = NULL, setor = NULL, empresas = NULL",
         "UPDATE gold.fct_fluxo_visitantes SET visitantes = NULL",
         "UPDATE gold.pub_resumo_cards SET valor_atual = NULL, periodo_ref = NULL"],
        ["not_null_fct_hospedagem_mensal_cnpj", "not_null_fct_hospedagem_mensal_periodo",
         "not_null_fct_hospedagem_mensal_leitos", "not_null_fct_hospedagem_mensal_ocupacao_pct",
         "not_null_fct_hospedagem_mensal_leitos_ocupados", "not_null_fct_emprego_setor_periodo",
         "not_null_fct_emprego_setor_setor", "not_null_fct_emprego_setor_vinculos",
         "not_null_fct_empresas_setor_periodo", "not_null_fct_empresas_setor_setor",
         "not_null_fct_empresas_setor_empresas", "not_null_fct_fluxo_visitantes_visitantes",
         "not_null_pub_resumo_cards_valor_atual", "not_null_pub_resumo_cards_periodo_ref"],
    ),
], ids=["relacionamentos", "valores", "nulos"])
def test_gold_rejeita_dados_invalidos(dbt_project, changes, expected):
    with duckdb.connect(str(dbt_project.database)) as db:
        for statement in changes:
            db.execute(statement)
    result = dbt_project.run("test", "--select", "path:models/gold")
    assert result.returncode == 1, result.stdout + result.stderr
    failures = failed_tests(dbt_project)
    for prefix in expected:
        assert any(name.startswith(prefix) for name in failures), (prefix, failures)
