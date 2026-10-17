"""Tabelas transacionais existentes para o recebimento e a autoria dos relatórios."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class RelatorioAdministrativo(Base):
    __tablename__ = "relatorio"
    __table_args__ = (UniqueConstraint("ano", "numero"), {"schema": "app"})

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True
    )
    numero: Mapped[int] = mapped_column(Integer)
    ano: Mapped[int] = mapped_column(Integer)
    titulo: Mapped[str] = mapped_column(Text)
    resumo: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(
        ARRAY(Text).with_variant(JSON, "sqlite"), default=list
    )
    url_pdf: Mapped[str] = mapped_column(Text)
    publicado_por: Mapped[int | None] = mapped_column(ForeignKey("app.usuario.id"))
    publicado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Auditoria(Base):
    __tablename__ = "auditoria"
    __table_args__ = {"schema": "app"}

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True
    )
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("app.usuario.id"))
    acao: Mapped[str] = mapped_column(Text)
    entidade: Mapped[str] = mapped_column(Text)
    entidade_id: Mapped[str] = mapped_column(Text)
    detalhe: Mapped[dict] = mapped_column(
        JSONB().with_variant(JSON, "sqlite"), default=dict
    )
    ocorrido_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
