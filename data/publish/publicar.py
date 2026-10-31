"""Publisher: copia as tabelas pub_* do gold (DuckDB) para o schema serving do Postgres (#9).

    python data/publish/publicar.py --duckdb data/target/observatorio.duckdb

Tudo acontece numa única transação: os dados antigos de serving só saem quando os novos entram.
Se qualquer passo falhar, o rollback deixa serving intacto e o site continua servindo a última
versão publicada — o princípio central da arquitetura (docs/arquitetura.md §2).

Proteções:
- Série vazia não é publicada (a não ser com --permitir-vazio): uma landing vazia por engano
  apagaria todo o conteúdo do portal.
- Checksum igual ao da última versão publicada → nada a fazer (a não ser com --forcar).

serving.relatorio espelha um snapshot de app.relatorio na mesma transação. O checksum final
combina o checksum do gold com esse snapshot, inclusive quando só os relatórios mudaram.

Auditoria (UC13), também na mesma transação: cada versão publicada gera um evento `publicou`
da entidade `versao`, com os uploads do painel que ela contém, e cada relatório que entrou ou
mudou gera um `publicou` da entidade `relatorio`.

Precisa de DATABASE_URL. Nunca imprime a URL: erros do driver saem só com o tipo da exceção.
"""

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import psycopg
from psycopg.types.json import Jsonb

from execucoes import Linhas, bloquear_execucao, concluir, contar_linhas

# (tabela em serving, tabela no gold). A ordem é a de carga: indicador antes de serie e
# resumo_card, que têm FK para ele. As colunas são as mesmas dos dois lados — o teste
# pub_colunas_iguais_ao_serving do dbt garante isso.
TABELAS = [
    ("indicador", "pub_indicador"),
    ("serie", "pub_serie"),
    ("resumo_card", "pub_resumo_cards"),
]
COLUNAS_RELATORIO = ("id", "numero", "ano", "titulo", "resumo", "tags", "url_pdf")


def ler_gold(caminho: Path) -> tuple[dict[str, tuple[list[str], list[tuple]]], tuple]:
    import duckdb

    with duckdb.connect(str(caminho), read_only=True) as gold:
        dados = {}
        for destino, origem in TABELAS:
            relacao = gold.sql(f"select * from gold.{origem}")
            dados[destino] = (relacao.columns, relacao.fetchall())
        versao = gold.sql("select versao, gerado_em, linhas, checksum from gold.pub_versao").fetchone()
    return dados, versao


def ler_uploads(caminho: Path) -> list[int]:
    """Uploads do painel com linhas que contribuem para os indicadores do gold."""
    import duckdb

    with duckdb.connect(str(caminho), read_only=True) as gold:
        # Mesmos filtros de fct_emprego_setor e fct_empresas_setor: CNAE fora do turismo não contribui.
        linhas = gold.sql(
            """select distinct _upload_id from (
                select _upload_id from silver.silver_hospedagem
                union all
                select _upload_id from silver.silver_emprego where setor is not null
                union all
                select _upload_id from silver.silver_empresas where setor is not null
                union all
                select _upload_id from silver.silver_fluxo
            ) where _upload_id is not null order by 1"""
        ).fetchall()
    return [linha[0] for linha in linhas]


def exportar_quarentena(caminho_duckdb: Path, destino: Path) -> int:
    """Linhas barradas no silver, para anexar ao run e o gestor ver o que corrigir."""
    import duckdb

    destino.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(caminho_duckdb), read_only=True) as gold:
        gold.sql(f"copy (select * from silver.silver_quarentena order by tipo, _arquivo) to '{destino}' (header)")
        return gold.sql("select count(*) from silver.silver_quarentena").fetchone()[0]


def checksum_publicacao(checksum_gold: str, relatorios: list[tuple]) -> str:
    """Hash determinístico dos metadados públicos e do caminho de cada PDF privado."""
    conteudo = json.dumps(
        {"gold": checksum_gold, "relatorios": relatorios},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256(conteudo.encode("utf-8")).hexdigest()


def publicar(
    dsn: str, dados: dict, versao: tuple, forcar: bool,
    uploads: list[int] | tuple = (),
    execucao_id: int | None = None, contagem: Linhas | None = None,
) -> str | Literal[False]:
    """Substitui serving atomicamente. Devolve a versão publicada ou False se nada mudou."""
    # psycopg: o bloco `with` faz commit no fim e rollback em qualquer exceção.
    # Mesmos parâmetros do scripts/check_infra.py e da API: o pooler do Supabase exige TLS, e um
    # timeout evita que o job fique preso numa conexão que não completa.
    with psycopg.connect(dsn, sslmode="require", connect_timeout=20) as conn, conn.cursor() as cur:
        # Protege também execuções locais concorrentes, além do concurrency do workflow.
        cur.execute("SELECT pg_advisory_xact_lock(31735)")
        if execucao_id is not None:
            if contagem is None:
                raise RuntimeError("Contagem de linhas obrigatória para registrar a publicação")
            upload_id = bloquear_execucao(cur, execucao_id, contagem)
        cur.execute(f"""SELECT {', '.join(COLUNAS_RELATORIO)}, publicado_por FROM app.relatorio WHERE NOT EXISTS (
            SELECT 1 FROM app.auditoria a WHERE a.entidade = 'relatorio'
            AND a.entidade_id = app.relatorio.id::text AND a.acao = 'retirou'
        ) ORDER BY id""")
        origem_relatorios = cur.fetchall()
        relatorios = [linha[:-1] for linha in origem_relatorios]
        autores = {linha[0]: linha[-1] for linha in origem_relatorios}
        checksum = checksum_publicacao(versao[3], relatorios)
        cur.execute("SELECT versao, checksum FROM serving.versao ORDER BY gerado_em DESC LIMIT 1")
        atual = cur.fetchone()
        if atual and atual[1] == checksum and not forcar:
            # Conteúdo igual, mas a origem pode ter mudado (nova planilha com os mesmos dados):
            # registra a nova procedência sem criar versão.
            cur.execute(
                """SELECT detalhe->'uploads' FROM app.auditoria
                   WHERE entidade = 'versao' AND entidade_id = %s
                   ORDER BY ocorrido_em DESC, id DESC LIMIT 1""",
                (atual[0],),
            )
            latest_audit = cur.fetchone()
            if latest_audit is None or sorted(latest_audit[0] or []) != sorted(uploads):
                cur.execute(
                    """INSERT INTO app.auditoria (usuario_id, acao, entidade, entidade_id, detalhe)
                       VALUES (NULL, 'atualizou_procedencia', 'versao', %s, %s)""",
                    (atual[0], Jsonb({"checksum": checksum, "uploads": list(uploads)})),
                )
            if execucao_id is not None:
                concluir(cur, execucao_id, upload_id, set(uploads), atual[0], contagem,
                         sem_mudanca=True)
            return False
        # Snapshot de nome/e-mail no evento: a trilha não muda se o cadastro mudar depois.
        cur.execute("SELECT id, nome, email FROM app.usuario")
        author_snapshots = {uid: {"nome": nome, "email": email} for uid, nome, email in cur.fetchall()}
        cur.execute(f"SELECT {', '.join(COLUNAS_RELATORIO)} FROM serving.relatorio")
        relatorios_anteriores = {linha[0]: linha for linha in cur.fetchall()}

        for tabela, _ in reversed(TABELAS):  # FKs: apaga quem referencia primeiro
            cur.execute(f"DELETE FROM serving.{tabela}")
        for tabela, _ in TABELAS:
            colunas, linhas = dados[tabela]
            with cur.copy(f"COPY serving.{tabela} ({', '.join(colunas)}) FROM STDIN") as copia:
                for linha in linhas:
                    copia.write_row(linha)

        cur.execute("DELETE FROM serving.relatorio")
        with cur.copy(f"COPY serving.relatorio ({', '.join(COLUNAS_RELATORIO)}) FROM STDIN") as copia:
            for linha in relatorios:
                copia.write_row(linha)

        agora = datetime.now(timezone.utc)
        versao_publicada = f"{agora:%Y%m%d%H%M%S%f}-{checksum[:12]}"
        cur.execute(
            "INSERT INTO serving.versao (versao, gerado_em, linhas, checksum) VALUES (%s, %s, %s, %s)",
            (versao_publicada, agora, versao[2], checksum),
        )
        # Sem usuário: quem pediu a publicação está no evento solicitou_publicacao do upload.
        cur.execute(
            """INSERT INTO app.auditoria (usuario_id, acao, entidade, entidade_id, detalhe)
               VALUES (NULL, 'publicou', 'versao', %s, %s)""",
            (versao_publicada, Jsonb({
                "linhas": versao[2], "checksum": checksum, "uploads": list(uploads),
            })),
        )
        for linha in relatorios:
            if relatorios_anteriores.get(linha[0]) == linha:
                continue
            cur.execute(
                """INSERT INTO app.auditoria (usuario_id, acao, entidade, entidade_id, detalhe)
                   VALUES (%s, 'publicou', 'relatorio', %s, %s)""",
                (autores[linha[0]], str(linha[0]), Jsonb({
                    "versao": versao_publicada, "numero": linha[1], "ano": linha[2],
                    **({"autor": author_snapshots[autores[linha[0]]]} if autores[linha[0]] in author_snapshots else {}),
                })),
            )
        if execucao_id is not None:
            concluir(cur, execucao_id, upload_id, set(uploads), versao_publicada, contagem,
                     sem_mudanca=False)
    return versao_publicada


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
    execucao_id = int(os.environ["EXECUCAO_ID"]) if os.environ.get("EXECUCAO_ID") else None
    contagem = contar_linhas(args.duckdb) if execucao_id is not None else None
    versao_publicada = publicar(
        dsn, dados, versao, args.forcar, ler_uploads(args.duckdb), execucao_id, contagem
    )
    if versao_publicada:
        print(f"Publicado: versão {versao_publicada} ({resumo})")
    else:
        print("Nada a publicar: conteúdo do gold e dos relatórios igual ao da versão em serving")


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
