from sqlalchemy import text
from sqlalchemy.orm import Session

from schemas.execucao import StatusExecucao


def listar(
    db: Session, status: StatusExecucao | None, upload_id: int | None,
    limite: int, offset: int,
) -> list[dict]:
    filtros = []
    params = {"limite": limite, "offset": offset}
    if status is not None:
        filtros.append("status = :status")
        params["status"] = status
    if upload_id is not None:
        filtros.append("upload_id = :upload_id")
        params["upload_id"] = upload_id
    where = "WHERE " + " AND ".join(filtros) if filtros else ""
    sql = text(f"""
        SELECT id, upload_id, run_id_gh, run_attempt, status, iniciado_em,
               finalizado_em, log_url, log_resumo, linhas_aceitas,
               linhas_rejeitadas, versao_publicada
        FROM app.execucao_pipeline
        {where}
        ORDER BY iniciado_em DESC, id DESC
        LIMIT :limite OFFSET :offset
    """)
    return [dict(linha) for linha in db.execute(sql, params).mappings()]
