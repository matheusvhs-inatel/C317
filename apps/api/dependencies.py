"""Autenticação Bearer e autorização reutilizáveis nas rotas administrativas."""

from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from database import get_db
from models.usuario import Usuario
from schemas.auth import Papel
from services.auth import ALGORITMO, DESTINATARIO, EMISSOR, chave_jwt

bearer = HTTPBearer(auto_error=False, scheme_name="SessaoAdmin", bearerFormat="JWT")


def credenciais_invalidas() -> HTTPException:
    return HTTPException(
        401, "Sessão inválida ou expirada", headers={"WWW-Authenticate": "Bearer"}
    )


def get_usuario_atual(
    credencial: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> Usuario:
    if credencial is None:
        raise credenciais_invalidas()
    try:
        dados = jwt.decode(
            credencial.credentials,
            chave_jwt(),
            algorithms=[ALGORITMO],
            issuer=EMISSOR,
            audience=DESTINATARIO,
            options={"require": ["sub", "iat", "exp", "iss", "aud"]},
        )
        usuario_id = int(dados["sub"])
        if not 0 < usuario_id <= 9223372036854775807:
            raise ValueError("Identificador inválido")
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise credenciais_invalidas() from None

    usuario = db.get(Usuario, usuario_id)
    if usuario is None or not usuario.ativo:
        raise credenciais_invalidas()
    return usuario


def exigir_papeis(*papeis: Papel):
    """O papel é lido do banco a cada acesso, inclusive após mudança de permissões."""

    def verificar(usuario: Annotated[Usuario, Depends(get_usuario_atual)]) -> Usuario:
        if usuario.papel not in papeis:
            raise HTTPException(403, "Permissão insuficiente")
        return usuario

    return verificar


exigir_editor = exigir_papeis("admin", "editor")
exigir_admin = exigir_papeis("admin")
