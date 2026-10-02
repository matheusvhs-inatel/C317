from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from schemas.serie import PontoSerie
from services import series

router = APIRouter(prefix="/series", tags=["series"])


@router.get("", response_model=list[PontoSerie])
def listar(
    indicador: Annotated[
        str, Query(min_length=1, description="Identificador do indicador")
    ],
    db: Annotated[Session, Depends(get_db)],
    de: Annotated[date | None, Query(description="Primeiro período, inclusive")] = None,
    ate: Annotated[date | None, Query(description="Último período, inclusive")] = None,
    setor: Annotated[
        str | None, Query(min_length=1, description="Setor a consultar")
    ] = None,
):
    """Consulta a série publicada por indicador, período e setor."""
    if de is not None and ate is not None and de > ate:
        raise HTTPException(
            status_code=422, detail="'de' deve ser anterior ou igual a 'ate'"
        )
    return series.listar(db, indicador, de, ate, setor)
