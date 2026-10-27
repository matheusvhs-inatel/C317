"""Ações administrativas sobre uploads recebidos (envio na task #30, UI na #31)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response
from sqlalchemy.orm import Session

from database import get_db
from dependencies import exigir_editor
from models.usuario import Usuario
from schemas.auth import ErroAutenticacao
from schemas.upload import PublicacaoEnfileirada
from services import uploads

router = APIRouter()


@router.post(
    "/{upload_id}/publicar",
    status_code=202,
    response_model=PublicacaoEnfileirada,
    responses={
        codigo: {"model": ErroAutenticacao, "description": descricao}
        for codigo, descricao in {
            401: "Sessão inválida ou expirada",
            403: "Permissão insuficiente",
            404: "Upload não encontrado",
            409: "Upload fora de revisão ou com execução em andamento",
            503: "Serviço indisponível",
        }.items()
    },
)
def publicar(
    resposta: Response,
    usuario: Annotated[Usuario, Depends(exigir_editor)],
    db: Annotated[Session, Depends(get_db)],
    upload_id: Annotated[int, Path(gt=0, le=9223372036854775807)],
):
    """Enfileira a execução do pipeline para o upload; a publicação é assíncrona."""
    resposta.headers["Cache-Control"] = "no-store"
    return uploads.publicar(db, usuario, upload_id)
