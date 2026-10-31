"""Uploads de planilhas pelo painel: envio e listagem (#30) e pedido de publicação (#32)."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Path, Response, UploadFile
from sqlalchemy.orm import Session

from database import get_db
from body_limits import LimitedMultipartRoute
from dependencies import exigir_editor
from models.usuario import Usuario
from schemas.auth import ErroAutenticacao
from schemas.upload import (
    PublicacaoEnfileirada,
    TipoDado,
    UploadRecebido,
    UploadResumo,
    ValidacaoUpload,
)
from services import uploads

router = APIRouter(route_class=LimitedMultipartRoute)

ERROS_SESSAO = {
    401: "Sessão inválida ou expirada",
    403: "Permissão insuficiente",
}


@router.get(
    "",
    response_model=list[UploadResumo],
    responses={
        codigo: {"model": ErroAutenticacao, "description": descricao}
        for codigo, descricao in {**ERROS_SESSAO, 503: "Serviço indisponível"}.items()
    },
)
def listar(
    resposta: Response,
    db: Annotated[Session, Depends(get_db)],
):
    """Lista os 200 uploads mais recentes, do mais novo para o mais antigo."""
    resposta.headers["Cache-Control"] = "no-store"
    return uploads.listar(db)


@router.get(
    "/{upload_id}/validacao",
    response_model=ValidacaoUpload,
    responses={
        codigo: {"model": ErroAutenticacao, "description": descricao}
        for codigo, descricao in {
            **ERROS_SESSAO,
            404: "Upload não encontrado",
            503: "Serviço indisponível",
        }.items()
    },
)
def validacao(
    resposta: Response,
    db: Annotated[Session, Depends(get_db)],
    upload_id: Annotated[int, Path(gt=0, le=9223372036854775807)],
):
    """Consulta até 200 rejeições salvas no recebimento; null para envios sem detalhes."""
    resposta.headers["Cache-Control"] = "no-store"
    return uploads.validacao(db, upload_id)


@router.post(
    "",
    status_code=201,
    response_model=UploadRecebido,
    responses={
        codigo: {"model": ErroAutenticacao, "description": descricao}
        for codigo, descricao in {
            **ERROS_SESSAO,
            409: "Planilha já enviada",
            413: "Planilha excede o tamanho permitido",
            502: "Falha no Storage",
            503: "Serviço indisponível",
        }.items()
    },
)
def enviar(
    resposta: Response,
    usuario: Annotated[Usuario, Depends(exigir_editor)],
    db: Annotated[Session, Depends(get_db)],
    tipo_dado: Annotated[TipoDado, Form()],
    arquivo: Annotated[
        UploadFile,
        File(description="CSV (separado por ; ou ,) ou XLSX, até 5 MiB por padrão"),
    ],
):
    """Valida a planilha contra o layout do tipo e a grava na landing do pipeline.

    Linhas inválidas não barram o envio: voltam em `rejeicoes` com o motivo, o mesmo da
    quarentena do silver. Responde 422 quando o arquivo não pode ser lido, faltam colunas
    do layout ou nenhuma linha é válida; nesses casos nada é gravado.
    """
    resposta.headers["Cache-Control"] = "no-store"
    conteudo = uploads.ler_planilha(arquivo)
    return uploads.receber(db, usuario, tipo_dado, arquivo.filename or "", conteudo)


@router.post(
    "/{upload_id}/publicar",
    status_code=202,
    response_model=PublicacaoEnfileirada,
    responses={
        codigo: {"model": ErroAutenticacao, "description": descricao}
        for codigo, descricao in {
            401: "Sessão inválida ou expirada",
            403: "Permissão insuficiente",
            404: "Upload não encontrado",
            409: "Upload fora de revisão ou com execução em andamento",
            503: "Serviço indisponível",
        }.items()
    },
)
def publicar(
    resposta: Response,
    usuario: Annotated[Usuario, Depends(exigir_editor)],
    db: Annotated[Session, Depends(get_db)],
    upload_id: Annotated[int, Path(gt=0, le=9223372036854775807)],
):
    """Enfileira a execução do pipeline para o upload; a publicação é assíncrona."""
    resposta.headers["Cache-Control"] = "no-store"
    return uploads.publicar(db, usuario, upload_id)


@router.delete(
    "/{upload_id}",
    status_code=204,
    responses={
        codigo: {"model": ErroAutenticacao, "description": descricao}
        for codigo, descricao in {
            **ERROS_SESSAO,
            404: "Upload não encontrado",
            409: "Upload já processado ou com execução em andamento",
            502: "Falha no Storage",
            503: "Serviço indisponível",
        }.items()
    },
)
def excluir(
    resposta: Response,
    usuario: Annotated[Usuario, Depends(exigir_editor)],
    db: Annotated[Session, Depends(get_db)],
    upload_id: Annotated[int, Path(gt=0, le=9223372036854775807)],
):
    """Descarta um envio pendente: apaga o registro e a planilha da landing."""
    resposta.headers["Cache-Control"] = "no-store"
    uploads.excluir(db, usuario, upload_id)
