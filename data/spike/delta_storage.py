"""Spike 1 (#14): delta-rs grava tabela Delta no object storage e o DuckDB lê de volta.

    python data/spike/delta_storage.py --destino /tmp/delta-spike            # disco local
    python data/spike/delta_storage.py --destino s3://c317/delta/spike       # S3 (Supabase, R2...)

Para S3, lê do ambiente: S3_ENDPOINT (ex.: https://<ref>.supabase.co/storage/v1/s3),
S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY e S3_REGION. No Supabase, essas chaves são as do
"S3 Connection" do Storage — a service_role não serve para o protocolo S3.

O que o spike verifica, com a série real publicada (gold.pub_serie):
1. delta-rs grava a versão 0 (particionada por indicador) e a versão 1 (uma "nova publicação");
2. delta-rs lê a versão atual e, por time travel, a versão 0 — o histórico entre publicações;
3. o DuckDB (extensão delta) lê a mesma tabela direto do storage e chega no mesmo conteúdo.

Nunca imprime endpoint nem chaves. Sai com código 1 se alguma verificação falhar.
"""

import argparse
import hashlib
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

import duckdb
import pyarrow as pa
import pyarrow.compute as pc
from deltalake import DeltaTable, write_deltalake

GOLD = Path(__file__).resolve().parent.parent / "target" / "observatorio.duckdb"


def opcoes_s3() -> dict[str, str]:
    endpoint = os.environ["S3_ENDPOINT"]
    return {
        "AWS_ENDPOINT_URL": endpoint,
        "AWS_ACCESS_KEY_ID": os.environ["S3_ACCESS_KEY_ID"],
        "AWS_SECRET_ACCESS_KEY": os.environ["S3_SECRET_ACCESS_KEY"],
        "AWS_REGION": os.environ.get("S3_REGION", "us-east-1"),
        "AWS_ALLOW_HTTP": "true" if endpoint.startswith("http://") else "false",
        # Supabase e R2 não oferecem o lock que o S3 da AWS usaria para escritas concorrentes.
        # É seguro com um único escritor — e o pipeline já garante isso (concurrency no workflow).
        "AWS_S3_ALLOW_UNSAFE_RENAME": "true",
    }


def para_tabela(relacao) -> pa.Table:
    """O DuckDB 1.5 devolve um leitor em lotes no .arrow(); versões anteriores, uma tabela."""
    resultado = relacao.arrow()
    return resultado.read_all() if isinstance(resultado, pa.RecordBatchReader) else resultado


def assinatura(tabela: pa.Table) -> str:
    """Hash do conteúdo, independente da ordem das linhas e das partições."""
    linhas = sorted(
        f"{r['indicador_id']}|{r['periodo']}|{r['setor']}|{r['valor']}"
        for r in tabela.select(["indicador_id", "periodo", "setor", "valor"]).to_pylist()
    )
    return hashlib.md5("\n".join(linhas).encode()).hexdigest()


def ler_com_duckdb(destino: str) -> pa.Table:
    con = duckdb.connect()
    con.sql("install delta; load delta; install httpfs; load httpfs")
    if destino.startswith("s3://"):
        url = urlsplit(os.environ["S3_ENDPOINT"])
        con.execute(
            "create secret spike (type s3, key_id ?, secret ?, region ?, endpoint ?, url_style 'path', use_ssl ?)",
            [os.environ["S3_ACCESS_KEY_ID"], os.environ["S3_SECRET_ACCESS_KEY"],
             os.environ.get("S3_REGION", "us-east-1"), url.netloc + url.path.rstrip("/"),
             url.scheme == "https"],
        )
    return para_tabela(con.sql(f"select indicador_id, periodo, setor, valor from delta_scan('{destino}')"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--destino", required=True)
    args = parser.parse_args()
    s3 = args.destino.startswith("s3://")
    opcoes = opcoes_s3() if s3 else None

    with duckdb.connect(str(GOLD), read_only=True) as gold:
        v0 = para_tabela(gold.sql("select indicador_id, periodo, setor, valor, fonte from gold.pub_serie"))
    # "Nova publicação": todos os valores de visitantes sobem 1%.
    eh_visitantes = pc.equal(v0["indicador_id"], "visitantes")
    v1 = v0.set_column(3, "valor", pc.if_else(eh_visitantes, pc.multiply(v0["valor"], 1.01), v0["valor"]))

    # O destino pode já ter versões de execuções anteriores (overwrite no Delta guarda o
    # histórico), então as checagens usam as versões criadas nesta execução, não 0 e 1.
    write_deltalake(args.destino, v0, mode="overwrite", partition_by=["indicador_id"], storage_options=opcoes)
    versao_v0 = DeltaTable(args.destino, storage_options=opcoes).version()
    write_deltalake(args.destino, v1, mode="overwrite", partition_by=["indicador_id"], storage_options=opcoes)

    tabela = DeltaTable(args.destino, storage_options=opcoes)
    atual = tabela.to_pyarrow_table()
    anterior = DeltaTable(args.destino, version=versao_v0, storage_options=opcoes).to_pyarrow_table()
    lido_duckdb = ler_com_duckdb(args.destino)

    checagens = [
        ("delta-rs gravou 2 versões nesta execução", tabela.version() == versao_v0 + 1,
         f"versões {versao_v0} e {tabela.version()}"),
        ("versão atual = 2ª publicação", assinatura(atual) == assinatura(v1), f"{atual.num_rows} linhas"),
        (f"time travel: versão {versao_v0} = 1ª publicação", assinatura(anterior) == assinatura(v0), f"{anterior.num_rows} linhas"),
        ("DuckDB lê o mesmo conteúdo", assinatura(lido_duckdb) == assinatura(v1), f"{lido_duckdb.num_rows} linhas"),
    ]
    print(f"Destino: {'S3 (' + args.destino + ')' if s3 else args.destino}")
    for nome, ok, detalhe in checagens:
        print(f"  {'PASS' if ok else 'FAIL'}  {nome} — {detalhe}")
    return 0 if all(ok for _, ok, _ in checagens) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:
        # Mensagens do object_store/httpfs podem conter o endpoint; mostramos só o tipo e o início.
        print(f"FAIL  {type(erro).__name__}: {str(erro).splitlines()[0][:160]}", file=sys.stderr)
        sys.exit(1)
