"""Conexão com o PostgreSQL e sessão SQLAlchemy usada pelos endpoints."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config import settings

# pool_pre_ping descarta conexões encerradas pelo pooler do Supabase enquanto estavam ociosas.
engine = create_engine(settings.sqlalchemy_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    """Base comum dos models; o Alembic lê os metadados daqui para gerar as migrações."""


def get_db() -> Iterator[Session]:
    """Dependência do FastAPI: abre uma sessão por requisição e a fecha ao final."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
