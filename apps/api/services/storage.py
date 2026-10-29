"""Acesso ao Supabase Storage pela API REST, sem SDK, como em scripts/check_infra.py."""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit, urlunsplit, parse_qsl, urlencode
from urllib.request import Request, urlopen

from config import settings

# Tempo de validade do link de download. Curto, porque o link é gerado a cada clique.
EXPIRACAO_SEGUNDOS = 300


class StorageError(RuntimeError):
    """Falha de Storage sem corpo da resposta, chave ou URL nos logs."""


def _escrever_objeto(
    caminho: str,
    conteudo: bytes,
    *,
    remover: bool = False,
    tipo: str = "application/pdf",
) -> None:
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise StorageError("Storage não configurado")
    base = settings.supabase_url.rstrip("/")
    bucket = quote(settings.supabase_storage_bucket, safe="")
    url = f"{base}/storage/v1/object/{bucket}"
    if not remover:
        url += "/" + quote(caminho, safe="/")
    chave = settings.supabase_service_role_key
    requisicao = Request(
        url,
        data=json.dumps({"prefixes": [caminho]}).encode() if remover else conteudo,
        headers={
            "apikey": chave,
            "Authorization": f"Bearer {chave}",
            "Content-Type": "application/json" if remover else tipo,
            "x-upsert": "false",
        },
        method="DELETE" if remover else "POST",
    )
    try:
        with urlopen(requisicao, timeout=30):
            pass
    except HTTPError as erro:
        raise StorageError(f"Storage respondeu HTTP {erro.code}") from None
    except (URLError, TimeoutError, OSError):
        raise StorageError("Storage indisponível") from None


def gravar_pdf(caminho: str, conteudo: bytes) -> None:
    """Cria o objeto privado; nunca sobrescreve um PDF já existente."""
    _escrever_objeto(caminho, conteudo)


def gravar_csv(caminho: str, conteudo: bytes) -> None:
    """Cria a planilha normalizada na landing; nunca sobrescreve um arquivo existente."""
    _escrever_objeto(caminho, conteudo, tipo="text/csv; charset=utf-8")


def remover_pdf(caminho: str) -> None:
    """Compensa uma gravação confirmada quando o banco recusa o recebimento."""
    _escrever_objeto(caminho, b"", remover=True)


# A remoção não depende do tipo do objeto; o nome genérico deixa o uso nas planilhas legível.
remover_objeto = remover_pdf


def url_assinada(caminho: str) -> str:
    """Gera uma URL temporária para baixar um objeto do bucket privado."""
    base = settings.supabase_url.rstrip("/")
    chave = settings.supabase_service_role_key
    bucket = quote(settings.supabase_storage_bucket, safe="")
    requisicao = Request(
        f"{base}/storage/v1/object/sign/{bucket}/{quote(caminho, safe='/')}",
        data=json.dumps({"expiresIn": EXPIRACAO_SEGUNDOS}).encode(),
        headers={"apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(requisicao, timeout=10) as resposta:
            # O Storage devolve um caminho relativo a /storage/v1, já com o token de acesso.
            url = f"{base}/storage/v1{json.load(resposta)['signedURL']}"
            partes = urlsplit(url)
            query = parse_qsl(partes.query) + [("download", "relatorio.pdf")]
            return urlunsplit(partes._replace(query=urlencode(query)))
    except HTTPError as erro:
        # O corpo do erro pode conter dados sensíveis; registrar somente o código HTTP.
        raise StorageError(f"Storage respondeu HTTP {erro.code}") from None
