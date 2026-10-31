"""Prova o scripts/privilegios.sql em banco descartável.

Aplica o script no banco da sessão (como o papel administrador do banco de
teste) e confere, via has_table_privilege, que api_app e publisher receberam
só os grants previstos — incluindo a negação de escrita indevida em serving
pela API e em app.usuario pelo publisher.
"""
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text



SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "privilegios.sql"

API_ESPERADO = {
    "serving.indicador": {"SELECT"},
    "app.usuario": {"SELECT"},
    "app.upload": {"SELECT", "INSERT", "UPDATE", "DELETE"},
    "app.relatorio": {"SELECT", "INSERT", "UPDATE", "DELETE"},
    "app.auditoria": {"SELECT", "INSERT"},
    "app.execucao_pipeline": {"SELECT", "INSERT", "UPDATE", "DELETE"},
    "app.login_limits": {"SELECT", "INSERT", "UPDATE", "DELETE"},
}

PUBLISHER_ESPERADO = {
    "serving.indicador": {"SELECT", "INSERT", "UPDATE", "DELETE"},
    "app.upload": {"SELECT", "UPDATE"},
    "app.execucao_pipeline": {"SELECT", "INSERT", "UPDATE"},
    "app.auditoria": {"SELECT", "INSERT"},
    "app.usuario": {"SELECT"},
    "app.relatorio": {"SELECT"},
}


@pytest.fixture(scope="module")
def papeis(banco_pg):
    """Aplica o script de privilégios uma vez no banco descartável da sessão."""
    engine = create_engine(banco_pg.replace("postgresql://", "postgresql+psycopg://", 1))
    # o script usa sintaxe de psql (\set, :'var'); aqui substituímos as variáveis
    sql = (
        SCRIPT.read_text(encoding="utf-8")
    )
    sql = "\n".join(
        linha
        for linha in sql.splitlines()
        if not linha.lstrip().startswith("\\")
        and not linha.lstrip().startswith("--")
        and "WITH PASSWORD" not in linha
    )
    # o bloco DO $$ ... $$; contém ';' internos: executa-o inteiro e só divide o resto
    # default privileges dependem do papel dono (postgres), ausente no banco do CI;
    # cobrem só tabelas futuras e ficam fora do que o teste prova
    sql = sql.split("ALTER DEFAULT PRIVILEGES")[0]
    inicio, fim = sql.index("DO $$"), sql.index("END\n$$;") + len("END\n$$;")
    trechos = [sql[inicio:fim]] + sql[fim:].split(";")
    with engine.begin() as conn:
        for trecho in trechos:
            if trecho.strip():
                conn.execute(text(trecho))
    yield engine
    engine.dispose()


def _grants(conn, papel, tabela):
    esq, nome = tabela.split(".")
    return {
        linha[0]
        for linha in conn.execute(
            text(
                "SELECT privilege_type FROM information_schema.role_table_grants "
                "WHERE grantee = :p AND table_schema = :s AND table_name = :t"
            ),
            {"p": papel, "s": esq, "t": nome},
        )
    }


def test_api_app_tem_apenas_os_grants_previstos(banco_pg, papeis):
    with papeis.connect() as conn:
        for tabela, esperado in API_ESPERADO.items():
            assert _grants(conn, "api_app", tabela) == esperado, tabela


def test_api_app_nao_escreve_em_serving_nem_em_usuario(banco_pg, papeis):
    with papeis.connect() as conn:
        assert _grants(conn, "api_app", "serving.indicador") == {"SELECT"}
        assert _grants(conn, "api_app", "app.usuario") == {"SELECT"}


def test_publisher_tem_apenas_os_grants_previstos(banco_pg, papeis):
    with papeis.connect() as conn:
        for tabela, esperado in PUBLISHER_ESPERADO.items():
            assert _grants(conn, "publisher", tabela) == esperado, tabela


def test_publisher_nao_escreve_usuario_nem_login_limits(banco_pg, papeis):
    with papeis.connect() as conn:
        assert "INSERT" not in _grants(conn, "publisher", "app.usuario")
        assert _grants(conn, "publisher", "app.login_limits") == set()


def test_papeis_sem_bypassrls_nem_superuser(banco_pg, papeis):
    with papeis.connect() as conn:
        linhas = {
            r[0]: (r[1], r[2])
            for r in conn.execute(
                text(
                    "SELECT rolname, rolsuper, rolbypassrls FROM pg_roles "
                    "WHERE rolname IN ('api_app','publisher')"
                )
            )
        }
    assert linhas == {"api_app": (False, False), "publisher": (False, False)}
