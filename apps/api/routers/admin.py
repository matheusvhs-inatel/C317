"""Router protegido do painel; registrar aqui as futuras rotas administrativas."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from dependencies import exigir_editor
from models.usuario import Usuario
from routers import auditoria, execucoes, relatorios_admin, uploads
from schemas.auth import ErroAutenticacao, UsuarioPublico

router = APIRouter(dependencies=[Depends(exigir_editor)], tags=["admin"])
router.include_router(relatorios_admin.router, prefix="/relatorios")
router.include_router(auditoria.router, prefix="/auditoria")
router.include_router(uploads.router, prefix="/uploads")
router.include_router(execucoes.router, prefix="/execucoes")


@router.get(
    "/me",
    response_model=UsuarioPublico,
    responses={
        401: {"model": ErroAutenticacao, "description": "Sessão inválida ou expirada"},
        403: {"model": ErroAutenticacao, "description": "Permissão insuficiente"},
        503: {"model": ErroAutenticacao, "description": "Autenticação não configurada"},
    },
)
def sessao(
    resposta: Response,
    usuario: Annotated[Usuario, Depends(exigir_editor)],
):
    """Consulta o usuário da sessão e seu papel atual, sem expor senha ou hash."""
    resposta.headers["Cache-Control"] = "no-store"
    return usuario
