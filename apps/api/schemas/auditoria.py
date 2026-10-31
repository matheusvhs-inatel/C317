"""Contrato da trilha de auditoria do painel (UC13)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

EntidadeAuditada = Literal["upload", "relatorio", "versao"]


class Autor(BaseModel):
    nome: str
    email: str


class EventoAuditoria(BaseModel):
    """Um registro de app.auditoria. `autor` nulo indica o pipeline (publicação automática)."""

    id: int
    ocorrido_em: datetime
    acao: str
    entidade: str
    entidade_id: str
    autor: Autor | None
    detalhe: dict[str, Any]
    retirado: bool = False
    excluido: bool = False


class PaginaAuditoria(BaseModel):
    itens: list[EventoAuditoria]
    # Total de eventos que atendem ao filtro, para a paginação do painel.
    total: int
