"""Mapeamento de app.execucao_pipeline, criada pela migração 0001 e ampliada na 0003."""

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


class ExecucaoPipeline(Base):
    __tablename__ = "execucao_pipeline"
    __table_args__ = {"schema": "app"}

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True
    )
    upload_id: Mapped[int | None] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("app.upload.id"),
    )
    run_id_gh: Mapped[str | None] = mapped_column(Text)
    run_attempt: Mapped[int] = mapped_column(Integer, server_default="1")
    status: Mapped[str] = mapped_column(Text, server_default="enfileirado")
    iniciado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finalizado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    log_url: Mapped[str | None] = mapped_column(Text)
    log_resumo: Mapped[str | None] = mapped_column(Text)
    linhas_aceitas: Mapped[int] = mapped_column(Integer, server_default="0")
    linhas_rejeitadas: Mapped[int] = mapped_column(Integer, server_default="0")
    versao_publicada: Mapped[str | None] = mapped_column(Text)
