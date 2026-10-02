from datetime import date, datetime

from pydantic import BaseModel


class PontoSerie(BaseModel):
    """Valor publicado para um indicador, período e setor."""

    indicador_id: str
    periodo: date
    setor: str
    valor: float | None
    fonte: str
    atualizado_em: datetime
