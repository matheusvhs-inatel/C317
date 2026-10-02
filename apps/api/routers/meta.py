from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from schemas.meta import Atualizacao
from services import meta

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/atualizacao", response_model=Atualizacao)
def atualizacao(db: Annotated[Session, Depends(get_db)]):
    """Devolve a versão mais recente publicada no schema de leitura."""
    versao = meta.atualizacao(db)
    if versao is None:
        raise HTTPException(status_code=404, detail="Nenhuma publicação disponível")
    return versao
