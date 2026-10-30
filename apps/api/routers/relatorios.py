import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from database import get_db
from schemas.relatorio import Relatorio
from services import relatorios, storage

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/relatorios", tags=["relatorios"])


@router.get("", response_model=list[Relatorio])
def listar(
    db: Annotated[Session, Depends(get_db)],
    ano: int | None = None,
    tag: str | None = None,
):
    """Lista os relatórios publicados, com filtro opcional por ano e por tag."""
    return relatorios.listar(db, ano, tag)


@router.get("/{relatorio_id}/download", response_class=RedirectResponse, status_code=307)
def download(relatorio_id: int, db: Annotated[Session, Depends(get_db)]):
    """Redireciona para um link temporário do PDF no storage, que continua privado."""
    caminho = relatorios.caminho_pdf(db, relatorio_id)
    if caminho is None:
        raise HTTPException(status_code=404, detail="Relatório não encontrado")
    try:
        return RedirectResponse(storage.url_assinada(caminho), status_code=307, headers={"Cache-Control": "no-store"})
    except Exception as erro:
        # Sem traceback/corpo/URL: o erro do transporte pode carregar credenciais.
        logger.error("Falha ao gerar link do relatório %s (%s)", relatorio_id, type(erro).__name__)
        raise HTTPException(status_code=502, detail="Não foi possível gerar o link do PDF") from None
