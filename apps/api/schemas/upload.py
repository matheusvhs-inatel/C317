"""Contratos do fluxo administrativo de uploads."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

TipoDado = Literal["hospedagem", "emprego", "empresas", "fluxo"]
StatusUpload = Literal["rascunho", "em_revisao", "publicado", "rejeitado"]


class Rejeicao(BaseModel):
    """Linha recusada na validação; o cabeçalho da planilha é a linha 1."""

    linha: int
    motivo: str


class UploadResumo(BaseModel):
    """Upload na listagem do painel (UC07)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nome_arquivo: str
    tipo_dado: TipoDado
    status: StatusUpload
    linhas_aceitas: int
    linhas_rejeitadas: int
    enviado_em: datetime
    execucao_ativa: bool = False


class UploadRecebido(UploadResumo):
    """Resposta do envio: o resumo mais o motivo das linhas recusadas.

    `rejeicoes` traz no máximo 200 linhas; o total está em `linhas_rejeitadas`.
    """

    rejeicoes: list[Rejeicao]


class ValidacaoUpload(BaseModel):
    """Amostra persistida da validação; null indica um envio antigo sem detalhes."""

    upload_id: int
    linhas_rejeitadas: int
    rejeicoes: list[Rejeicao] | None


class PublicacaoEnfileirada(BaseModel):
    """Resposta do pedido de publicação: a execução foi registrada, não publicada."""

    execucao_id: int
    upload_id: int
    status: Literal["enfileirado"] = "enfileirado"
    modo: Literal["workflow_dispatch", "cron"]
    mensagem: str
