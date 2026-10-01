"""Acesso ao Supabase Storage pela API REST, sem SDK, como em scripts/check_infra.py."""

import json
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from config import settings

# Tempo de validade do link de download. Curto, porque o link é gerado a cada clique.
EXPIRACAO_SEGUNDOS = 300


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
            return f"{base}/storage/v1{json.load(resposta)['signedURL']}"
    except HTTPError as erro:
        # O motivo (ex.: "Object not found") vem no corpo da resposta, não na mensagem do HTTPError.
        raise RuntimeError(f"Storage respondeu HTTP {erro.code}: {erro.read().decode()[:300]}") from erro
