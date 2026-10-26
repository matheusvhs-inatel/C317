"""Senhas Argon2 e JWT de curta duração, identificado apenas pelo ID da conta."""

from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

import jwt
from fastapi import HTTPException
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from config import settings
from models.usuario import Usuario
from schemas.auth import Token, UsuarioNovo

ALGORITMO = "HS256"
EMISSOR = "c317-api"
DESTINATARIO = "c317-admin"
_senhas = PasswordHash.recommended()
# Também verifica um hash quando o e-mail não existe, evitando o retorno antecipado.
_hash_ficticio = _senhas.hash(token_urlsafe(32))


def chave_jwt() -> str:
    chave = settings.jwt_secret.get_secret_value()
    if not chave:
        raise HTTPException(503, "Autenticação não configurada")
    return chave


def autenticar(db: Session, email: str, senha: str) -> Usuario | None:
    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    hash_armazenado = usuario.senha_hash if usuario else _hash_ficticio
    try:
        senha_valida = _senhas.verify(senha, hash_armazenado)
    except (UnknownHashError, ValueError):
        senha_valida = False
    if not senha_valida or usuario is None or not usuario.ativo:
        return None
    if usuario.papel not in ("admin", "editor"):
        return None
    return usuario


def emitir_token(usuario: Usuario) -> Token:
    agora = datetime.now(timezone.utc)
    duracao = timedelta(minutes=settings.jwt_expire_minutes)
    token = jwt.encode(
        {
            "sub": str(usuario.id),
            "iat": agora,
            "exp": agora + duracao,
            "iss": EMISSOR,
            "aud": DESTINATARIO,
        },
        chave_jwt(),
        algorithm=ALGORITMO,
    )
    return Token(access_token=token, expires_in=int(duracao.total_seconds()))


def criar_usuario(db: Session, dados: UsuarioNovo) -> Usuario:
    usuario = Usuario(
        nome=dados.nome,
        email=dados.email,
        senha_hash=_senhas.hash(dados.senha.get_secret_value()),
        papel=dados.papel,
        ativo=True,
    )
    db.add(usuario)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError("Já existe um usuário com esse e-mail") from None
    db.refresh(usuario)
    return usuario
