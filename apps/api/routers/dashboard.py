from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from schemas.resumo_card import ResumoCard
from services import dashboard

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/resumo", response_model=list[ResumoCard])
def resumo(db: Annotated[Session, Depends(get_db)]):
    """Lista os cards de resumo publicados para o dashboard."""
    return dashboard.resumo(db)
