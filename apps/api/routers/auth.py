"""Única rota administrativa anônima: troca credenciais por uma sessão JWT."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from database import get_db
from schemas.auth import ErroAutenticacao, Login, Token
from services import auth, login_limits

router = APIRouter(tags=["autenticação"])


@router.post(
    "/login",
    response_model=Token,
    responses={
        429: {"model": ErroAutenticacao, "description": "Limite de tentativas; aguarde Retry-After", "headers": {"Retry-After": {"description": "Segundos até nova tentativa", "schema": {"type": "integer"}}}},
        401: {"model": ErroAutenticacao, "description": "E-mail ou senha inválidos"},
        503: {"model": ErroAutenticacao, "description": "Autenticação não configurada"},
    },
)
def login(
    dados: Login,
    request: Request,
    resposta: Response,
    db: Annotated[Session, Depends(get_db)],
):
    """Autentica um usuário ativo; credenciais incorretas recebem a mesma resposta."""
    auth.chave_jwt()
    login_limits.check_limit(db, dados.email, login_limits.client_origin(request))
    usuario = auth.autenticar(db, dados.email, dados.senha.get_secret_value())
    if usuario is None:
        raise HTTPException(
            401, "E-mail ou senha inválidos", headers={"WWW-Authenticate": "Bearer"}
        )
    login_limits.reset_account(db, dados.email)
    resposta.headers["Cache-Control"] = "no-store"
    resposta.headers["Pragma"] = "no-cache"
    return auth.emitir_token(usuario)
