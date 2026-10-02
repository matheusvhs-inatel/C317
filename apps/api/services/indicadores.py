from sqlalchemy import text
from sqlalchemy.orm import Session


def listar(db: Session) -> list[dict]:
    """Lê o catálogo público de indicadores em ordem estável."""
    sql = text("""
        SELECT indicador_id, nome, unidade, descricao, fonte, metodologia, periodicidade
        FROM serving.indicador
        ORDER BY nome, indicador_id
    """)
    return [dict(linha) for linha in db.execute(sql).mappings()]
