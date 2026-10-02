from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session


def listar(
    db: Session, indicador: str, de: date | None, ate: date | None, setor: str | None
) -> list[dict]:
    """Filtra a série publicada sem alterar ou recalcular seus valores."""
    filtros = ["indicador_id = :indicador"]
    params: dict = {"indicador": indicador}
    if de is not None:
        filtros.append("periodo >= :de")
        params["de"] = de
    if ate is not None:
        filtros.append("periodo <= :ate")
        params["ate"] = ate
    if setor is not None:
        filtros.append("setor = :setor")
        params["setor"] = setor

    sql = text(f"""
        SELECT indicador_id, periodo, setor, valor, fonte, atualizado_em
        FROM serving.serie
        WHERE {" AND ".join(filtros)}
        ORDER BY periodo, setor
    """)
    return [dict(linha) for linha in db.execute(sql, params).mappings()]
