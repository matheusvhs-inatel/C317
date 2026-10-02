"""Publisher: copia as tabelas pub_* do gold (DuckDB) para o schema serving do Postgres (#9).

    python data/publish/publicar.py --duckdb data/target/observatorio.duckdb

Tudo acontece numa única transação: os dados antigos de serving só saem quando os novos entram.
Se qualquer passo falhar, o rollback deixa serving intacto e o site continua servindo a última
versão publicada — o princípio central da arquitetura (docs/arquitetura.md §2).

Proteções:
- Série vazia não é publicada (a não ser com --permitir-vazio): uma landing vazia por engano
  apagaria todo o conteúdo do portal.
- Checksum igual ao da última versão publicada → nada a fazer (a não ser com --forcar).

serving.relatorio fica de fora até existir a publicação de relatórios pelo painel (UC08, #35):
ele espelha app.relatorio, que ainda não tem conteúdo, e espelhá-lo agora apagaria o relatório
de exemplo do seed.

Precisa de DATABASE_URL. Nunca imprime a URL: erros do driver saem só com o tipo da exceção.
"""

import argparse
import os
import re
import sys
from pathlib import Path

import duckdb
import psycopg

# (tabela em serving, tabela no gold). A ordem é a de carga: indicador antes de serie e
# resumo_card, que têm FK para ele. As colunas são as mesmas dos dois lados — o teste
# pub_colunas_iguais_ao_serving do dbt garante isso.
TABELAS = [
    ("indicador", "pub_indicador"),
    ("serie", "pub_serie"),
    ("resumo_card", "pub_resumo_cards"),
]


def ler_gold(caminho: Path) -> tuple[dict[str, tuple[list[str], list[tuple]]], tuple]:
    with duckdb.connect(str(caminho), read_only=True) as gold:
        dados = {}
        for destino, origem in TABELAS:
            relacao = gold.sql(f"select * from gold.{origem}")
            dados[destino] = (relacao.columns, relacao.fetchall())
        versao = gold.sql("select versao, gerado_em, linhas, checksum from gold.pub_versao").fetchone()
    return dados, versao


def exportar_quarentena(caminho_duckdb: Path, destino: Path) -> int:
    """Linhas barradas no silver, para anexar ao run e o gestor ver o que corrigir."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(caminho_duckdb), read_only=True) as gold:
        gold.sql(f"copy (select * from silver.silver_quarentena order by tipo, _arquivo) to '{destino}' (header)")
        return gold.sql("select count(*) from silver.silver_quarentena").fetchone()[0]


def publicar(dsn: str, dados: dict, versao: tuple, forcar: bool) -> bool:
    """Substitui o conteúdo de serving numa transação. Devolve False se nada mudou."""
    # psycopg: o bloco `with` faz commit no fim e rollback em qualquer exceção.
    # Mesmos parâmetros do scripts/check_infra.py e da API: o pooler do Supabase exige TLS, e um
    # timeout evita que o job fique preso numa conexão que não completa.
    with psycopg.connect(dsn, sslmode="require", connect_timeout=20) as conn, conn.cursor() as cur:
        cur.execute("SELECT checksum FROM serving.versao ORDER BY gerado_em DESC LIMIT 1")
        atual = cur.fetchone()
        if atual and atual[0] == versao[3] and not forcar:
            return False

        for tabela, _ in reversed(TABELAS):  # FKs: apaga quem referencia primeiro
            cur.execute(f"DELETE FROM serving.{tabela}")
        for tabela, _ in TABELAS:
            colunas, linhas = dados[tabela]
            with cur.copy(f"COPY serving.{tabela} ({', '.join(colunas)}) FROM STDIN") as copia:
                for linha in linhas:
                    copia.write_row(linha)

        cur.execute(
            "INSERT INTO serving.versao (versao, gerado_em, linhas, checksum) VALUES (%s, %s, %s, %s)",
            versao,
        )
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--duckdb", type=Path, required=True, help="banco gerado pelo dbt build")
    parser.add_argument("--quarentena-csv", type=Path, help="exporta silver_quarentena para este CSV")
    parser.add_argument("--forcar", action="store_true", help="publica mesmo com checksum igual")
    parser.add_argument("--permitir-vazio", action="store_true", help="aceita publicar série vazia")
    args = parser.parse_args()

    if args.quarentena_csv:
        n = exportar_quarentena(args.duckdb, args.quarentena_csv)
        print(f"Quarentena: {n} linhas exportadas para {args.quarentena_csv}")

    dados, versao = ler_gold(args.duckdb)
    resumo = ", ".join(f"{t}={len(dados[t][1])}" for t, _ in TABELAS)
    if not dados["serie"][1] and not args.permitir_vazio:
        raise RuntimeError(f"série vazia ({resumo}); nada foi publicado — confira a landing")

    if not os.environ.get("DATABASE_URL"):
        raise RuntimeError("variável DATABASE_URL não configurada")
    dsn = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    if publicar(dsn, dados, versao, args.forcar):
        print(f"Publicado: versão {versao[0]} ({resumo})")
    else:
        print(f"Nada a publicar: checksum igual ao da versão em serving ({versao[3][:8]})")


def mascarar(mensagem: str) -> str:
    """Remove host, IP e usuário de uma mensagem do driver, mantendo o motivo da falha.

    Os logs do Actions deste repositório são públicos; sem o motivo, porém, uma falha de
    conexão vira só "OperationalError" e não dá para diagnosticar."""
    mensagem = re.sub(r'"[^"]*"', '"<oculto>"', mensagem)                      # host e usuário entre aspas
    mensagem = re.sub(r"\(([0-9a-fA-F:.]+)\)", "(<ip>)", mensagem)            # (1.2.3.4) ou (::1)
    mensagem = re.sub(r"\b[\w.-]+\.supabase\.(co|com)\b", "<host>", mensagem)
    mensagem = re.sub(r"\bpostgres\.[a-z0-9]+\b", "<usuario>", mensagem)
    return " | ".join(linha.strip() for linha in mensagem.splitlines() if linha.strip())[:400]


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:
        if isinstance(erro, RuntimeError):
            motivo = str(erro)
        elif isinstance(erro, psycopg.Error):
            motivo = f"{type(erro).__name__}: {mascarar(str(erro))}"
        else:
            motivo = type(erro).__name__
        print(f"ERRO na publicação (serving não foi alterado): {motivo}", file=sys.stderr)
        sys.exit(1)
