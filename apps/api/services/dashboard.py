from sqlalchemy import text
from sqlalchemy.orm import Session


def resumo(db: Session) -> list[dict]:
    """Lê os cards já calculados pelo plano analítico."""
    sql = text("""
        SELECT indicador_id, valor_atual, variacao_pct, periodo_ref
        FROM serving.resumo_card
        ORDER BY indicador_id
    """)
    return [dict(linha) for linha in db.execute(sql).mappings()]
