"""Relatório somente leitura e sem DSN/segredos. Coordenar produção com o operador.

API_DATABASE_URL e PUBLISHER_DATABASE_URL são credenciais reais de cada componente.
Sem ambas, nenhum acesso é feito. Nunca imprime valores de configuração ou erros do driver.
"""

import json
import os
import sys
import psycopg


def auditar(dsn):
    with psycopg.connect(
        dsn.replace("postgresql+psycopg://", "postgresql://", 1),
        sslmode="require",
        connect_timeout=10,
    ) as db:
        db.execute("SET TRANSACTION READ ONLY")
        role = db.execute(
            "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        tls = db.execute(
            "SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()"
        ).fetchone()
        tabelas = db.execute("""SELECT n.nspname, c.relname, c.relrowsecurity,
            has_table_privilege(current_user,c.oid,'SELECT'),
            has_table_privilege(current_user,c.oid,'INSERT'),
            has_table_privilege(current_user,c.oid,'UPDATE'),
            has_table_privilege(current_user,c.oid,'DELETE')
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname IN ('app','serving') AND c.relkind='r'
            ORDER BY 1,2""").fetchall()
        return {
            "tls": bool(tls and tls[0]),
            "superuser": role[0],
            "bypass_rls": role[1],
            "tabelas": [
                dict(
                    zip(
                        (
                            "schema",
                            "tabela",
                            "rls",
                            "select",
                            "insert",
                            "update",
                            "delete",
                        ),
                        t,
                        strict=True,
                    )
                )
                for t in tabelas
            ],
        }


def main():
    if not all(
        os.environ.get(key) for key in ("API_DATABASE_URL", "PUBLISHER_DATABASE_URL")
    ):
        print(
            "Configure as duas credenciais no ambiente; nenhum acesso executado.",
            file=sys.stderr,
        )
        return 1
    try:
        resultado = {
            nome: auditar(os.environ[chave])
            for nome, chave in [
                ("api", "API_DATABASE_URL"),
                ("publisher", "PUBLISHER_DATABASE_URL"),
            ]
        }
    except Exception:
        print(
            "Não foi possível verificar; detalhes omitidos para proteger credenciais.",
            file=sys.stderr,
        )
        return 1
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
