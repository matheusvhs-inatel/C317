from typing import Annotated

from pydantic import BaseModel, Field, Json, StringConstraints, field_validator


class Relatorio(BaseModel):
    """Relatório publicado. O caminho do PDF no storage não é exposto: o download passa pela API."""

    id: int
    numero: int
    ano: int
    titulo: str
    resumo: str | None
    tags: list[str]


class RelatorioEntrada(BaseModel):
    numero: int = Field(gt=0, le=2147483647)
    ano: int = Field(ge=1900, le=2100)
    titulo: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)
    ]
    resumo: str | None = Field(default=None, max_length=5000)
    tags: Json[list[str]]

    @field_validator("resumo")
    @classmethod
    def normalizar_resumo(cls, valor: str | None) -> str | None:
        return valor.strip() or None if valor is not None else None

    @field_validator("tags")
    @classmethod
    def validar_temas(cls, valores: list[str]) -> list[str]:
        temas = [valor.strip() for valor in valores]
        if len(temas) > 20 or any(not tema or len(tema) > 80 for tema in temas):
            raise ValueError("Informe até 20 temas não vazios, de até 80 caracteres")
        if len({tema.casefold() for tema in temas}) != len(temas):
            raise ValueError("Os temas não podem se repetir")
        return temas


class RelatorioRecebido(BaseModel):
    """Recebimento confirmado; a publicação pública é assíncrona pelo publisher."""

    id: int
