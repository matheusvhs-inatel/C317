"""Disparo do workflow do pipeline pela API REST do GitHub, sem SDK e sem retries."""

import json
import logging
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

from config import settings

logger = logging.getLogger(__name__)

TIMEOUT_SEGUNDOS = 10


class DispatchError(RuntimeError):
    """Falha de disparo sem corpo da resposta, token ou URL nos detalhes."""


class _SemRedirecionamento(HTTPRedirectHandler):
    """Bloqueia redirects: seguir um 30x mandaria o token do GitHub a outro host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = build_opener(_SemRedirecionamento)

# Apelido do transporte para os testes trocarem por um stub sem rede.
urlopen = _opener.open


def disparar(upload_id: int | None) -> None:
    """Cria um workflow_dispatch do pipeline para o upload. Só HTTP 204 é sucesso."""
    token = settings.gh_dispatch_token.get_secret_value()
    if not token:
        raise DispatchError("Integração com o GitHub Actions não configurada")
    repo = "/".join(
        quote(parte, safe="") for parte in settings.gh_dispatch_repo.split("/")
    )
    workflow = quote(settings.gh_dispatch_workflow, safe="")
    url = (
        f"https://api.github.com/repos/{repo}"
        f"/actions/workflows/{workflow}/dispatches"
    )
    corpo = json.dumps(
        {"ref": settings.gh_dispatch_ref, "inputs": {"upload_id": str(upload_id) if upload_id is not None else ""}}
    ).encode()
    requisicao = Request(
        url,
        data=corpo,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(requisicao, timeout=TIMEOUT_SEGUNDOS) as resposta:
            if resposta.status != 204:
                raise DispatchError("GitHub Actions recusou o disparo")
    except HTTPError:
        # O corpo do erro não é lido: pode repetir informação sensível da requisição.
        raise DispatchError("GitHub Actions recusou o disparo") from None
    except (URLError, TimeoutError, OSError):
        # Em timeout o GitHub pode ter aceitado o disparo; o chamador decide se informa
        # o fallback do cron em vez de tentar de novo e arriscar execução duplicada.
        raise DispatchError("GitHub Actions indisponível") from None
