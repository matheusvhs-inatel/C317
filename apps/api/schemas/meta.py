from datetime import datetime

from pydantic import BaseModel


class Atualizacao(BaseModel):
    """Identificação da publicação mais recente."""

    versao: str
    gerado_em: datetime
