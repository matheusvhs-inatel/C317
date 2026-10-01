from pydantic import BaseModel


class Relatorio(BaseModel):
    """Relatório publicado. O caminho do PDF no storage não é exposto: o download passa pela API."""

    id: int
    numero: int
    ano: int
    titulo: str
    resumo: str | None
    tags: list[str]
