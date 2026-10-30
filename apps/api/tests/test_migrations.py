"""Sanidade do DAG de migrações: head único e o merge 0004 cobre os dois ramos.

Roda sem banco nem credenciais: só lê os scripts de versão do Alembic.
"""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

RAIZ_API = Path(__file__).resolve().parents[1]


def script():
    config = Config()
    config.set_main_option("script_location", str(RAIZ_API / "migrations"))
    return ScriptDirectory.from_config(config)


def test_head_unico():
    assert len(script().get_heads()) == 1


def test_merge_0004_unira_os_dois_ramos():
    assert script().get_revision("0004").down_revision == (
        "0003",
        "0003_login_limits",
    )


def test_dag_cobre_os_dois_pais_e_o_merge():
    revisoes = {rev.revision for rev in script().walk_revisions()}
    assert {"0003", "0003_login_limits", "0004"} <= revisoes
