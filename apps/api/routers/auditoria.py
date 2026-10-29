"""Trilha de auditoria do painel (UC13): quem publicou o quê e quando."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from database import get_db
from schemas.auditoria import EntidadeAuditada, PaginaAuditoria
from schemas.auth import ErroAutenticacao
from services import auditoria

router = APIRouter()


@router.get(
    "",
    response_model=PaginaAuditoria,
    responses={
        codigo: {"model": ErroAutenticacao, "description": descricao}
        for codigo, descricao in {
            401: "Sessão inválida ou expirada",
            403: "Permissão insuficiente",
            503: "Serviço indisponível",
        }.items()
    },
)
def listar(
    resposta: Response,
    db: Annotated[Session, Depends(get_db)],
    entidade: Annotated[
        EntidadeAuditada | None,
        Query(description="upload, relatorio ou versao (publicação dos dados)"),
    ] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    deslocamento: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
):
    """Lista os eventos de auditoria, do mais recente para o mais antigo."""
    resposta.headers["Cache-Control"] = "no-store"
    return auditoria.listar(db, entidade, limite, deslocamento)
