"""Contratos do fluxo administrativo de uploads."""

from typing import Literal

from pydantic import BaseModel


class PublicacaoEnfileirada(BaseModel):
    """Resposta do pedido de publicação: a execução foi registrada, não publicada."""

    execucao_id: int
    upload_id: int
    status: Literal["enfileirado"] = "enfileirado"
    modo: Literal["workflow_dispatch", "cron"]
    mensagem: str
