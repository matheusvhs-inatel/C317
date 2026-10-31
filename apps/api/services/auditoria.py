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
        retiradas = set(db.execute(select(Auditoria.entidade, Auditoria.entidade_id).where(Auditoria.acao == "retirou")).all())
        excluidos = set(db.execute(select(Auditoria.entidade, Auditoria.entidade_id).where(Auditoria.acao == "excluiu")).all())
    except SQLAlchemyError:
        raise HTTPException(503, "Não foi possível consultar a auditoria") from None
    itens = [_build_event(*linha) for linha in linhas]
    for item in itens:
        item.retirado = (item.entidade, item.entidade_id) in retiradas
        item.excluido = (item.entidade, item.entidade_id) in excluidos
    return PaginaAuditoria(total=total, itens=itens)


def _build_event(evento: Auditoria, nome: str | None, email: str | None) -> EventoAuditoria:
    # Prefere o snapshot gravado no evento; o cadastro atual só cobre eventos antigos.
    detalhe = dict(evento.detalhe or {})
    snapshot = detalhe.pop("autor", None)
    detalhe.pop("rejeicoes", None)
    if isinstance(snapshot, dict) and snapshot.get("nome") and snapshot.get("email"):
        autor = Autor(nome=snapshot["nome"], email=snapshot["email"])
    elif nome is not None:
        autor = Autor(nome=nome, email=email)
    elif evento.usuario_id is not None:
        autor = Autor(nome="Usuário removido", email="")
    else:
        autor = None
    return EventoAuditoria(
        id=evento.id,
        ocorrido_em=evento.ocorrido_em,
        acao=evento.acao,
        entidade=evento.entidade,
        entidade_id=evento.entidade_id,
        autor=autor,
        detalhe=detalhe,
    )
