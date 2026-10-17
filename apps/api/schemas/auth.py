"""Contrato do login e dos dados de sessão; hashes nunca saem da API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

Papel = Literal["admin", "editor"]


class Login(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+$")
    senha: SecretStr = Field(min_length=1, max_length=1024)

    @field_validator("email", mode="before")
    @classmethod
    def normalizar_email(cls, valor):
        return valor.strip().lower() if isinstance(valor, str) else valor


class UsuarioNovo(Login):
    nome: str = Field(min_length=1, max_length=200)
    senha: SecretStr = Field(min_length=12, max_length=1024)
    papel: Papel = "editor"

    @field_validator("nome", mode="before")
    @classmethod
    def normalizar_nome(cls, valor):
        return valor.strip() if isinstance(valor, str) else valor


class UsuarioPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    email: str
    papel: Papel


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class ErroAutenticacao(BaseModel):
    detail: str
