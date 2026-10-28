from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from database import get_db
from schemas.auth import ErroAutenticacao
from schemas.execucao import ExecucaoPipeline, StatusExecucao
from services import execucoes

router = APIRouter()


@router.get(
    "", response_model=list[ExecucaoPipeline],
    responses={
        401: {"model": ErroAutenticacao, "description": "Sessão inválida ou expirada"},
        403: {"model": ErroAutenticacao, "description": "Permissão insuficiente"},
    },
)
def listar(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    status: StatusExecucao | None = None,
    upload_id: Annotated[int | None, Query(gt=0, le=9223372036854775807)] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=2147483647)] = 0,
):
    """Execuções mais recentes primeiro; consulta exclusiva de admin/editor (UC11)."""
    response.headers["Cache-Control"] = "no-store"
    return execucoes.listar(db, status, upload_id, limite, offset)
