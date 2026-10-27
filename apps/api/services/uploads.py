"""Solicitação de publicação de uploads: registra a execução e dispara o pipeline."""

import logging

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from models.execucao_pipeline import ExecucaoPipeline
from models.relatorio import Auditoria
from models.upload import Upload
from models.usuario import Usuario
from schemas.upload import PublicacaoEnfileirada
from services import github_actions

logger = logging.getLogger(__name__)

STATUS_ATIVOS = ("enfileirado", "executando")

MENSAGEM_DISPATCH = (
    "Solicitação de publicação aceita. O pipeline foi disparado e a publicação "
    "será concluída em segundo plano."
)
MENSAGEM_CRON = (
    "Disparo imediato indisponível. O upload permanece em revisão e será "
    "reprocessado no próximo ciclo automático, previsto a cada 30 minutos."
)


def publicar(db: Session, usuario: Usuario, upload_id: int) -> PublicacaoEnfileirada:
    """Enfileira uma execução para o upload e tenta o workflow_dispatch do GitHub.

    A execução e a auditoria são confirmadas ANTES da chamada externa: uma nova
    solicitação concorrente deve encontrar a execução ativa em vez de disparar o
    pipeline duas vezes. Quem lê a fila e atualiza o status ao fim do run é a
    conciliação da #33 — o cron atual reprocessa os CSVs do Storage, não esta tabela.
    """
    try:
        # O bloqueio da linha serializa solicitações concorrentes do mesmo upload.
        upload = db.scalar(
            select(Upload).where(Upload.id == upload_id).with_for_update()
        )
        if upload is None:
            raise HTTPException(404, "Upload não encontrado")
        if upload.status != "em_revisao":
            raise HTTPException(409, "O upload não está em revisão")
        ativa = db.scalar(
            select(ExecucaoPipeline.id)
            .where(
                ExecucaoPipeline.upload_id == upload_id,
                ExecucaoPipeline.status.in_(STATUS_ATIVOS),
            )
            .limit(1)
        )
        if ativa is not None:
            raise HTTPException(
                409, "Já existe uma execução em andamento para este upload"
            )
        execucao = ExecucaoPipeline(upload_id=upload_id, status="enfileirado")
        db.add(execucao)
        db.flush()
        execucao_id = execucao.id
        db.add(
            Auditoria(
                usuario_id=usuario.id,
                acao="solicitou_publicacao",
                entidade="upload",
                entidade_id=str(upload_id),
                detalhe={"execucao_id": execucao_id},
            )
        )
        db.flush()
    except HTTPException:
        raise
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Não foi possível registrar a execução") from None

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        # Uma queda na confirmação pode ocorrer depois de o commit ter sido aplicado;
        # sem certeza, não disparamos o workflow. A linha eventual fica para a
        # conciliação de status da execução (task #33).
        logger.error(
            "Confirmação da execução incerta; confira execucao_pipeline id=%s "
            "antes de um novo disparo para upload %s",
            execucao_id,
            upload_id,
        )
        raise HTTPException(
            503, "Não foi possível confirmar o registro da execução"
        ) from None

    try:
        github_actions.disparar(upload_id)
    except github_actions.DispatchError:
        # A execução enfileirada permanece para a conciliação (#33); os dados do
        # upload voltam a ser processados no próximo ciclo do cron, que monta todos
        # os CSVs do Storage. Sem retries — em timeout o GitHub pode ter aceitado.
        logger.warning(
            "Disparo do workflow indisponível para upload %s; execução %s aguarda "
            "a conciliação e os dados seguem para o cron",
            upload_id,
            execucao_id,
        )
        return PublicacaoEnfileirada(
            execucao_id=execucao_id,
            upload_id=upload_id,
            modo="cron",
            mensagem=MENSAGEM_CRON,
        )
    return PublicacaoEnfileirada(
        execucao_id=execucao_id,
        upload_id=upload_id,
        modo="workflow_dispatch",
        mensagem=MENSAGEM_DISPATCH,
    )
