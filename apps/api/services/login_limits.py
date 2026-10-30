"""Janela fixa compartilhada em PostgreSQL; cabeçalhos só de proxies explícitos."""

import hashlib
import hmac
import ipaddress
import math
import time
from fastapi import HTTPException, Request
from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from config import settings
from models.login_limits import LoginLimit


def client_origin(request: Request) -> str:
    peer = request.client.host if request.client else "desconhecido"
    try:
        address = ipaddress.ip_address(peer)
    except ValueError:
        return peer
    networks = [ipaddress.ip_network(cidr) for cidr in settings.login_trusted_proxies]

    def trusted(ip):
        return any(ip in rede for rede in networks)

    if not trusted(address):
        return str(address)
    headers = request.headers.getlist("x-forwarded-for")
    if len(headers) != 1:
        return str(address)
    parts = headers[0].split(",")
    if len(parts) > 16:
        return str(address)
    try:
        chain = [ipaddress.ip_address(p.strip()) for p in parts]
    except ValueError:
        return str(address)
    for candidate in reversed(chain):
        if not trusted(address):
            break
        address = candidate
    return str(address)


def _key(kind: str, value: str) -> str:
    return hmac.new(
        settings.jwt_secret.get_secret_value().encode(),
        f"login:{kind}:{value}".encode(),
        hashlib.sha256,
    ).hexdigest()


def reset_account(db: Session, email: str) -> None:
    """Após login bem-sucedido, zera o contador da conta (a origem continua contada)."""
    try:
        db.execute(
            delete(LoginLimit).where(
                LoginLimit.key == _key("conta", email.strip().lower())
            )
        )
        db.commit()
    except SQLAlchemyError:
        # Não impede um login já validado; o contador expira com a janela.
        db.rollback()


def check_limit(db: Session, email: str, ip: str, now: float | None = None) -> None:
    now = time.time() if now is None else now
    timestamp = int(now)
    window = settings.login_window_seconds
    table = LoginLimit.__table__
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    retry_after = 0
    try:
        db.execute(delete(LoginLimit).where(LoginLimit.resets_at <= timestamp))
        # A origem é contada primeiro: uma origem bloqueada não cria infinitos e-mails no banco.
        for kind, value, limit in (
            ("origem", ip, settings.login_origin_limit),
            ("conta", email.strip().lower(), settings.login_account_limit),
        ):
            key = _key(kind, value)
            statement = insert(table).values(
                key=key, attempts=1, resets_at=timestamp + window
            )
            statement = statement.on_conflict_do_update(
                index_elements=[table.c.key],
                set_={
                    "attempts": case(
                        (table.c.resets_at <= timestamp, 1),
                        (table.c.attempts <= limit, table.c.attempts + 1),
                        else_=table.c.attempts,
                    ),
                    "resets_at": case(
                        (table.c.resets_at <= timestamp, timestamp + window),
                        else_=table.c.resets_at,
                    ),
                },
            ).returning(table.c.attempts, table.c.resets_at)
            count, resets_at = db.execute(statement).one()
            if count > limit:
                retry_after = max(1, math.ceil(resets_at - now))
                break
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Não foi possível validar o acesso") from None
    if retry_after:
        raise HTTPException(
            429,
            "Muitas tentativas. Tente novamente mais tarde.",
            headers={"Retry-After": str(retry_after), "Cache-Control": "no-store"},
        )
