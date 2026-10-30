"""Contadores efêmeros compartilhados entre processos e instâncias da API."""

from sqlalchemy import BigInteger, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class LoginLimit(Base):
    __tablename__ = "login_limits"
    __table_args__ = {"schema": "app"}
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    attempts: Mapped[int] = mapped_column(Integer)
    resets_at: Mapped[int] = mapped_column(BigInteger, index=True)
