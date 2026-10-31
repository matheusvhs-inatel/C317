"""Monta a landing local que o dbt lê: dados simulados do repositório + uploads do Storage.

    python data/publish/montar_landing.py --destino data/landing

1. Copia `data/mock/landing/<tipo>/*.csv` — a série simulada, que faz o papel de histórico
   enquanto não há dados reais (issue #5).
2. Baixa `landing/<tipo>/*.csv` do bucket do Supabase Storage — os uploads do painel (M6),
   gravados pela API como `<upload_id>__<nome>.csv`. No silver, o upload mais recente vence o
   histórico na mesma chave, então um upload corrige o mock sem apagar nada.

Sem SUPABASE_URL configurado (desenvolvimento local), o passo 2 é pulado com aviso. Nunca imprime
URL nem chave: erros do Storage saem só com o status HTTP.
"""

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

TIPOS = ("hospedagem", "emprego", "empresas", "fluxo")
MOCKS = Path(__file__).resolve().parent.parent / "mock" / "landing"


def copiar_mocks(destino: Path) -> int:
    total = 0
    for tipo in TIPOS:
        for csv in sorted((MOCKS / tipo).glob("*.csv")):
            (destino / tipo).mkdir(parents=True, exist_ok=True)
            shutil.copy2(csv, destino / tipo / csv.name)
            total += 1
    return total


def _storage(metodo: str, url: str, chave: str, corpo: dict | None = None) -> bytes:
    cabecalhos = {"apikey": chave, "Authorization": f"Bearer {chave}"}
    dados = None
    if corpo is not None:
        dados = json.dumps(corpo).encode()
        cabecalhos["Content-Type"] = "application/json"
    try:
        with urlopen(Request(url, data=dados, headers=cabecalhos, method=metodo), timeout=30) as r:
            return r.read()
    except HTTPError as erro:
        raise RuntimeError(f"Storage respondeu HTTP {erro.code}") from None


PAGINA = 1000


def _listar(base: str, bucket: str, chave: str, pasta: str) -> list[dict]:
    """Lista a pasta inteira. O Storage devolve no máximo `limit` itens por chamada, então
    segue pedindo páginas até vir uma incompleta — sem isso, uma pasta com mais de 1000
    arquivos perderia o excedente sem aviso, e a landing é remontada do zero a cada run."""
    itens, offset = [], 0
    while True:
        pagina = json.loads(_storage(
            "POST", f"{base}/storage/v1/object/list/{bucket}", chave,
            {"prefix": pasta, "limit": PAGINA, "offset": offset, "sortBy": {"column": "name", "order": "asc"}},
        ))
        itens.extend(pagina)
        if len(pagina) < PAGINA:
            return itens
        offset += PAGINA


def ler_retirados() -> set[str]:
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise RuntimeError("DATABASE_URL é necessário para respeitar as retiradas de dados")
    import psycopg
    with psycopg.connect(dsn.replace("postgresql+psycopg://", "postgresql://", 1),
                         sslmode="require", connect_timeout=20) as db:
        return {r[0] for r in db.execute(
            "SELECT entidade_id FROM app.auditoria WHERE entidade = 'upload' AND acao = 'retirou'"
        )}


def baixar_uploads(destino: Path) -> int:
    base = os.environ.get("SUPABASE_URL", "").rstrip("/")
    if not base:
        print("AVISO: SUPABASE_URL não configurado; usando só os dados simulados.")
        return 0
    chave = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not chave:
        raise RuntimeError("SUPABASE_URL configurado, mas falta SUPABASE_SERVICE_ROLE_KEY")
    bucket = quote(os.environ.get("SUPABASE_STORAGE_BUCKET", "c317"), safe="")
    prefixo = os.environ.get("STORAGE_LANDING_PREFIX", "landing/").strip("/")

    retirados = ler_retirados()
    total = 0
    for tipo in TIPOS:
        pasta = f"{prefixo}/{tipo}"
        # Entradas sem id são subpastas; só arquivos .csv entram na landing.
        for item in (i for i in _listar(base, bucket, chave, pasta) if i.get("id") and i["name"].endswith(".csv")):
            if item["name"].split("__", 1)[0] in retirados:
                continue
            caminho = quote(f"{pasta}/{item['name']}", safe="/")
            conteudo = _storage("GET", f"{base}/storage/v1/object/{bucket}/{caminho}", chave)
            (destino / tipo).mkdir(parents=True, exist_ok=True)
            (destino / tipo / item["name"]).write_bytes(conteudo)
            total += 1
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--destino", type=Path, required=True)
    args = parser.parse_args()

    if args.destino.exists():
        shutil.rmtree(args.destino)  # a landing local é sempre remontada do zero
    args.destino.mkdir(parents=True)

    mocks = copiar_mocks(args.destino)
    uploads = baixar_uploads(args.destino)
    print(f"Landing montada em {args.destino}: {mocks} arquivos simulados + {uploads} uploads do Storage")


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:  # mensagens de urllib podem conter a URL do projeto
        motivo = str(erro) if isinstance(erro, RuntimeError) else type(erro).__name__
        print(f"ERRO ao montar a landing: {motivo}", file=sys.stderr)
        sys.exit(1)
