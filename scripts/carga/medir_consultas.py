"""Mede o tempo de execução, dentro do PostgreSQL, das consultas das rotas públicas (#43).

Complementa o Locust: o Locust mede a latência que o usuário sente (rede + API + banco); aqui
o EXPLAIN ANALYZE isola só a leitura no serving, que é o que a meta de ~20 ms da arquitetura
descreve. São as mesmas consultas de apps/api/services/. Só leitura: nenhuma escrita no banco.

Uso, com DATABASE_URL apontando para o banco a medir:

    python scripts/carga/medir_consultas.py > docs/milestones/m7-carga/consultas.json
"""
import json
import os
import statistics
import sys

import psycopg

REPETICOES = 30

CONSULTAS = {
    "/api/v1/indicadores": (
        "SELECT indicador_id, nome, unidade, descricao, fonte, metodologia, periodicidade "
        "FROM serving.indicador ORDER BY nome, indicador_id",
        {},
    ),
    "/api/v1/dashboard/resumo": (
        "SELECT indicador_id, valor_atual, variacao_pct, periodo_ref "
        "FROM serving.resumo_card ORDER BY indicador_id",
        {},
    ),
    "/api/v1/series": (
        "SELECT indicador_id, periodo, setor, valor, fonte, atualizado_em "
        "FROM serving.serie WHERE indicador_id = %(indicador)s ORDER BY periodo, setor",
        {"indicador": "visitantes"},
    ),
}


def percentil(valores: list[float], p: float) -> float:
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, round(p / 100 * (len(ordenados) - 1)))]


def main() -> None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL não definida")
    url = url.replace("postgresql+psycopg://", "postgresql://", 1)

    resultado = {}
    with psycopg.connect(url, connect_timeout=20) as conn:
        conn.read_only = True
        for rota, (sql, params) in CONSULTAS.items():
            tempos = []
            for _ in range(REPETICOES):
                plano = conn.execute(
                    "EXPLAIN (ANALYZE, FORMAT JSON) " + sql, params
                ).fetchone()[0][0]
                tempos.append(plano["Planning Time"] + plano["Execution Time"])
            resultado[rota] = {
                "repeticoes": REPETICOES,
                "linhas": plano["Plan"]["Actual Rows"],
                "p50_ms": round(statistics.median(tempos), 3),
                "p95_ms": round(percentil(tempos, 95), 3),
                "max_ms": round(max(tempos), 3),
            }
    json.dump(resultado, sys.stdout, ensure_ascii=False, indent=2)
    print()


if __name__ == "__main__":
    main()
