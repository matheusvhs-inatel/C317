"""Resultado assíncrono de publicação ou retirada de conteúdo."""
from typing import Literal
from pydantic import BaseModel


class ResultadoPublicacao(BaseModel):
    modo: Literal["workflow_dispatch", "cron"]
    mensagem: str
