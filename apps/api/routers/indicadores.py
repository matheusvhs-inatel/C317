from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from schemas.indicador import Indicador
from services import indicadores

router = APIRouter(prefix="/indicadores", tags=["indicadores"])


@router.get("", response_model=list[Indicador])
def listar(db: Annotated[Session, Depends(get_db)]):
    """Lista os indicadores publicados e sua fonte e metodologia."""
    return indicadores.listar(db)
