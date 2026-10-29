"""Mapeamento de app.upload, já criada pela migração 0001 (recebimento na task #30)."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Upload(Base):
    __tablename__ = "upload"
    __table_args__ = {"schema": "app"}

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True
    )
    usuario_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("app.usuario.id"),
    )
    nome_arquivo: Mapped[str] = mapped_column(Text)
    caminho_landing: Mapped[str] = mapped_column(Text)
    hash_sha256: Mapped[str] = mapped_column(Text, unique=True)
    tipo_dado: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="rascunho")
    linhas_aceitas: Mapped[int] = mapped_column(Integer, server_default="0")
    linhas_rejeitadas: Mapped[int] = mapped_column(Integer, server_default="0")
    enviado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
