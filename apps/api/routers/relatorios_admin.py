"""Contrato multipart do formulário de relatórios (PR #88)."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from database import get_db
from body_limits import LimitedMultipartRoute
from dependencies import exigir_editor
from models.usuario import Usuario
from schemas.auth import ErroAutenticacao
from schemas.relatorio import RelatorioEntrada, RelatorioRecebido
from services import relatorios_admin

router = APIRouter(route_class=LimitedMultipartRoute)


@router.post(
    "",
    status_code=201,
    response_model=RelatorioRecebido,
    responses={
        codigo: {"model": ErroAutenticacao, "description": descricao}
        for codigo, descricao in {
            401: "Sessão inválida ou expirada",
            403: "Permissão insuficiente",
            409: "Número e ano já cadastrados",
            413: "PDF excede o tamanho permitido",
            415: "PDF inválido ou protegido por senha",
            502: "Falha no Storage",
            503: "Serviço indisponível",
        }.items()
    },
)
def enviar(
    usuario: Annotated[Usuario, Depends(exigir_editor)],
    db: Annotated[Session, Depends(get_db)],
    numero: Annotated[int, Form(gt=0, le=2147483647)],
    ano: Annotated[int, Form(ge=1900, le=2100)],
    titulo: Annotated[str, Form(min_length=1, max_length=250)],
    arquivo: Annotated[
        UploadFile, File(description="PDF sem senha, até 10 MiB por padrão")
    ],
    resumo: Annotated[str, Form(max_length=5000)] = "",
    tags: Annotated[
        str, Form(description="Array JSON de temas, sem vazios ou repetições")
    ] = "[]",
):
    """Recebe o PDF e os metadados; só o publisher o torna público após o pipeline."""
    try:
        dados = RelatorioEntrada(
            numero=numero, ano=ano, titulo=titulo, resumo=resumo, tags=tags
        )
    except ValidationError as erro:
        erros = [
            {"loc": ["body", *item["loc"]], "msg": item["msg"], "type": item["type"]}
            for item in erro.errors()
        ]
        raise RequestValidationError(erros) from None
    conteudo = relatorios_admin.ler_pdf(arquivo)
    return RelatorioRecebido(id=relatorios_admin.receber(db, usuario, dados, conteudo))
