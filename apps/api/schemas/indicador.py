from pydantic import BaseModel


class Indicador(BaseModel):
    """Metadados de um indicador publicado."""

    indicador_id: str
    nome: str
    unidade: str
    descricao: str | None
    fonte: str
    metodologia: str | None
    periodicidade: str
