from datetime import date

from pydantic import BaseModel


class ResumoCard(BaseModel):
    """Card calculado e publicado pelo pipeline."""

    indicador_id: str
    valor_atual: float | None
    variacao_pct: float | None
    periodo_ref: date | None
