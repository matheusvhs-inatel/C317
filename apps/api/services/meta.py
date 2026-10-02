from sqlalchemy import text
from sqlalchemy.orm import Session


def atualizacao(db: Session) -> dict | None:
    """Lê o carimbo da publicação mais recente."""
    sql = text("""
        SELECT versao, gerado_em
        FROM serving.versao
        ORDER BY gerado_em DESC, versao DESC
        LIMIT 1
    """)
    linha = db.execute(sql).mappings().first()
    return dict(linha) if linha is not None else None
