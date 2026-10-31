"""Solicitações de publicação e retirada; somente o publisher altera serving."""
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from models.execucao_pipeline import ExecucaoPipeline
from models.relatorio import Auditoria, RelatorioAdministrativo
from models.upload import Upload
from models.usuario import Usuario
from schemas.publicacao import ResultadoPublicacao
from services import github_actions


def _disparar() -> ResultadoPublicacao:
    try:
        github_actions.disparar(None)
    except github_actions.DispatchError:
        return ResultadoPublicacao(modo="cron", mensagem=(
            "Solicitação registrada, mas o disparo imediato falhou. "
            "O agendamento tentará aplicar a alteração no próximo ciclo."
        ))
    return ResultadoPublicacao(modo="workflow_dispatch", mensagem=(
        "Publicação solicitada agora. Acompanhe em Execuções; "
        "o portal será atualizado quando o processamento terminar."
    ))


def publicar(db: Session, usuario: Usuario) -> ResultadoPublicacao:
    try:
        db.add(Auditoria(usuario_id=usuario.id, acao="solicitou_publicacao",
                         entidade="versao", entidade_id="proxima", detalhe={}))
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Não foi possível registrar a publicação") from None
    return _disparar()


def retirar(db: Session, usuario: Usuario, entidade: str, item_id: int) -> ResultadoPublicacao:
    try:
        # Serializa com o início e a promoção do pipeline. Uma landing já baixada
        # não pode ser promovida depois da confirmação de uma retirada.
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(31733)"))
            db.execute(text("SELECT pg_advisory_xact_lock(31735)"))
        # Só um run em andamento bloqueia: ele pode ter baixado a landing e ainda
        # promover uma versão com este conteúdo. `enfileirado` é só a solicitação
        # aguardando conciliação — nenhum run baixou landing por ela ainda, então
        # a retirada registrada agora já vale para a montagem do próximo ciclo.
        if db.scalar(select(ExecucaoPipeline.id).where(
            ExecucaoPipeline.status == "executando"
        ).limit(1)) is not None:
            raise HTTPException(409, "Aguarde o pipeline terminar antes de remover uma publicação")
        modelo = Upload if entidade == "upload" else RelatorioAdministrativo
        item = db.scalar(select(modelo).where(modelo.id == item_id).with_for_update())
        if item is None:
            raise HTTPException(404, "Conteúdo não encontrado")
        retirada = db.scalar(select(Auditoria.id).where(
            Auditoria.acao == "retirou", Auditoria.entidade == entidade,
            Auditoria.entidade_id == str(item_id),
        ).limit(1))
        if retirada is not None:
            raise HTTPException(409, "A retirada deste conteúdo já foi solicitada")
        db.add(Auditoria(usuario_id=usuario.id, acao="retirou", entidade=entidade,
                         entidade_id=str(item_id), detalhe={
                             "autor": {"nome": usuario.nome, "email": usuario.email},
                             "arquivo": item.nome_arquivo if entidade == "upload" else item.titulo,
                         }))
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Não foi possível registrar a retirada") from None
    return _disparar()
