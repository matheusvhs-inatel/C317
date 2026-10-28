"""Consulta da trilha de auditoria: só leitura de app.auditoria, nunca de serving."""

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from models.relatorio import Auditoria
from models.usuario import Usuario
from schemas.auditoria import Autor, EventoAuditoria, PaginaAuditoria


def listar(
    db: Session, entidade: str | None, limite: int, deslocamento: int
) -> PaginaAuditoria:
    """Eventos do mais recente para o mais antigo, com nome e e-mail de quem os fez."""
    filtro = [] if entidade is None else [Auditoria.entidade == entidade]
    consulta = (
        select(Auditoria, Usuario.nome, Usuario.email)
        # outer join: eventos do pipeline não têm usuário, e um usuário pode ter sido removido.
        .outerjoin(Usuario, Usuario.id == Auditoria.usuario_id)
        .where(*filtro)
        .order_by(Auditoria.ocorrido_em.desc(), Auditoria.id.desc())
        .limit(limite)
        .offset(deslocamento)
    )
    try:
        total = db.scalar(select(func.count()).select_from(Auditoria).where(*filtro))
        linhas = db.execute(consulta).all()
    except SQLAlchemyError:
        raise HTTPException(503, "Não foi possível consultar a auditoria") from None
    return PaginaAuditoria(
        total=total,
        itens=[
            EventoAuditoria(
                id=evento.id,
                ocorrido_em=evento.ocorrido_em,
                acao=evento.acao,
                entidade=evento.entidade,
                entidade_id=evento.entidade_id,
                autor=Autor(nome=nome, email=email) if nome is not None else None,
                detalhe=evento.detalhe,
            )
            for evento, nome, email in linhas
        ],
    )
