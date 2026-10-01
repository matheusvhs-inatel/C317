from sqlalchemy import text
from sqlalchemy.orm import Session


def listar(db: Session, ano: int | None, tag: str | None) -> list[dict]:
    """Relatórios de serving.relatorio, do mais recente para o mais antigo."""
    filtros, params = [], {}
    if ano is not None:
        filtros.append("ano = :ano")
        params["ano"] = ano
    if tag is not None:
        filtros.append(":tag = ANY(tags)")
        params["tag"] = tag

    where = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    sql = f"""
        SELECT id, numero, ano, titulo, resumo, tags
        FROM serving.relatorio
        {where}
        ORDER BY ano DESC, numero DESC
    """
    return [dict(linha) for linha in db.execute(text(sql), params).mappings()]


def caminho_pdf(db: Session, relatorio_id: int) -> str | None:
    """Caminho do PDF dentro do bucket, ou None se o relatório não existir."""
    sql = text("SELECT url_pdf FROM serving.relatorio WHERE id = :id")
    return db.execute(sql, {"id": relatorio_id}).scalar_one_or_none()
