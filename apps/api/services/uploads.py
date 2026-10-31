"""Uploads do painel: recebimento e validação da planilha (#30) e pedido de publicação (#32)."""

import hashlib
import logging
from datetime import UTC, datetime

from fastapi import HTTPException, UploadFile
from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from config import settings
from models.execucao_pipeline import ExecucaoPipeline
from models.relatorio import Auditoria
from models.upload import Upload
from models.usuario import Usuario
from schemas.upload import (
    PublicacaoEnfileirada,
    Rejeicao,
    UploadRecebido,
    UploadResumo,
    ValidacaoUpload,
)
from services import github_actions, planilhas, storage

logger = logging.getLogger(__name__)

# Limite de motivos persistidos e devolvidos; o total vem em linhas_rejeitadas.
MAX_REJEICOES = 200


def ler_planilha(arquivo: UploadFile) -> bytes:
    conteudo = arquivo.file.read(settings.upload_max_bytes + 1)
    if len(conteudo) > settings.upload_max_bytes:
        raise HTTPException(413, "A planilha excede o tamanho permitido")
    return conteudo


def listar(db: Session) -> list[UploadResumo]:
    try:
        ativa = (
            select(ExecucaoPipeline.id)
            .where(
                ExecucaoPipeline.upload_id == Upload.id,
                ExecucaoPipeline.status.in_(STATUS_ATIVOS),
            )
            .exists()
        )
        return [
            UploadResumo.model_validate(upload).model_copy(update={"execucao_ativa": pendente})
            for upload, pendente in db.execute(
                select(Upload, ativa)
                .order_by(Upload.enviado_em.desc(), Upload.id.desc())
                .limit(200)
            )
        ]
    except SQLAlchemyError:
        raise HTTPException(503, "Não foi possível consultar os uploads") from None


def _compensar_storage(caminho: str) -> None:
    try:
        storage.remover_objeto(caminho)
    except storage.StorageError:
        logger.error("Planilha órfã na landing pendente de conciliação: %s", caminho)


def validacao(db: Session, upload_id: int) -> ValidacaoUpload:
    try:
        upload = db.get(Upload, upload_id)
        if upload is None:
            raise HTTPException(404, "Upload não encontrado")
        detalhe = db.scalar(
            select(Auditoria.detalhe)
            .where(
                Auditoria.entidade == "upload",
                Auditoria.entidade_id == str(upload_id),
                Auditoria.acao == "recebeu",
            )
            .order_by(Auditoria.id)
            .limit(1)
        )
        return ValidacaoUpload(
            upload_id=upload.id,
            linhas_rejeitadas=upload.linhas_rejeitadas,
            rejeicoes=[] if upload.linhas_rejeitadas == 0 else (detalhe or {}).get("rejeicoes"),
        )
    except SQLAlchemyError:
        raise HTTPException(503, "Não foi possível consultar a validação do upload") from None


def receber(
    db: Session, usuario: Usuario, tipo_dado: str, nome_arquivo: str, conteudo: bytes
) -> UploadRecebido:
    """Valida a planilha, grava a versão normalizada na landing e registra o upload.

    O upload nasce `rascunho` e passa a `em_revisao` só depois de a planilha estar na
    landing, na mesma transação: é esse estado que libera o pedido de publicação.
    """
    try:
        resultado = planilhas.processar(tipo_dado, nome_arquivo, conteudo)
    except planilhas.PlanilhaInvalida as erro:
        raise HTTPException(422, str(erro)) from None
    if resultado.linhas_aceitas == 0:
        linha, motivo = resultado.rejeicoes[0]
        raise HTTPException(
            422, f"Nenhuma linha válida na planilha (linha {linha}: {motivo})"
        )

    nome = planilhas.nome_original(nome_arquivo)
    # O hash é do CSV gravado na landing, o mesmo `_hash` que o bronze calcula. Como a
    # normalização é determinística, o reenvio do mesmo arquivo continua sendo barrado.
    hash_sha256 = hashlib.sha256(resultado.csv).hexdigest()
    upload = Upload(
        usuario_id=usuario.id,
        nome_arquivo=nome,
        caminho_landing="",
        hash_sha256=hash_sha256,
        tipo_dado=tipo_dado,
        status="rascunho",
        linhas_aceitas=resultado.linhas_aceitas,
        linhas_rejeitadas=len(resultado.rejeicoes),
        enviado_em=datetime.now(UTC),
    )
    db.add(upload)
    try:
        # Reserva o hash no banco antes de gravar o objeto, inclusive sob concorrência.
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Esta planilha já foi enviada") from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Não foi possível registrar o upload") from None

    # Convenção do pipeline: o prefixo <upload_id>__ vira _upload_id no bronze.
    caminho = (
        f"{settings.storage_landing_prefix}{tipo_dado}/"
        f"{upload.id}__{planilhas.nome_landing(nome)}.csv"
    )
    upload.caminho_landing = caminho
    try:
        storage.gravar_csv(caminho, resultado.csv)
    except storage.StorageError:
        db.rollback()
        # Em timeout o Storage pode ter criado o objeto. Não presumir que a gravação falhou.
        logger.error("Confira eventual planilha sem registro após falha de envio: %s", caminho)
        raise HTTPException(502, "Não foi possível armazenar a planilha") from None

    upload.status = "em_revisao"
    rejeicoes = [
        Rejeicao(linha=linha, motivo=motivo.replace("\x00", r"\u0000"))
        for linha, motivo in resultado.rejeicoes[:MAX_REJEICOES]
    ]
    try:
        db.add(
            Auditoria(
                usuario_id=usuario.id,
                acao="recebeu",
                entidade="upload",
                entidade_id=str(upload.id),
                detalhe={
                    "tipo_dado": tipo_dado,
                    "sha256": hash_sha256,
                    "sha256_original": hashlib.sha256(conteudo).hexdigest(),
                    "bytes": len(conteudo),
                    "linhas_aceitas": resultado.linhas_aceitas,
                    "linhas_rejeitadas": len(resultado.rejeicoes),
                    "rejeicoes": [rejeicao.model_dump() for rejeicao in rejeicoes],
                },
            )
        )
        db.flush()
    except SQLAlchemyError:
        db.rollback()
        _compensar_storage(caminho)
        raise HTTPException(503, "Não foi possível registrar a auditoria") from None

    # Montada antes do commit, que expira os atributos do objeto.
    resposta = UploadRecebido(
        id=upload.id,
        nome_arquivo=nome,
        tipo_dado=tipo_dado,
        status=upload.status,
        linhas_aceitas=upload.linhas_aceitas,
        linhas_rejeitadas=upload.linhas_rejeitadas,
        enviado_em=upload.enviado_em,
        rejeicoes=rejeicoes,
    )
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        # Uma queda na confirmação pode ocorrer depois de o commit ter sido aplicado.
        # Preservar a planilha evita apagar um arquivo que já tem registro no banco.
        logger.error(
            "Confirmação do upload incerta; confira o upload %s e o objeto %s",
            resposta.id,
            caminho,
        )
        raise HTTPException(503, "Não foi possível confirmar o recebimento da planilha") from None
    return resposta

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


def excluir(db: Session, usuario: Usuario, upload_id: int) -> None:
    """Descarta um envio pendente: some da lista e a planilha sai da landing.

    Só uploads ainda não processados (`rascunho`/`em_revisao`) podem ser excluídos
    — `publicado` e `rejeitado` são histórico do pipeline. QUALQUER execução ativa
    bloqueia a exclusão: um run do cron em andamento pode já ter baixado a planilha
    para o diretório local e publicá-la mesmo após a remoção do Storage. O objeto
    sai do Storage ANTES do commit: se a remoção falhar, nada muda e o envio pode
    ser excluído de novo; o contrário deixaria uma planilha órfã na landing que o
    próximo ciclo publicaria depois do descarte. A auditoria fica: `entidade_id`
    é texto e sobrevive à remoção da linha.
    """
    try:
        # O advisory lock é o mesmo (e na mesma ordem — antes do lock da linha)
        # do `iniciar` em data/publish/execucoes.py: enquanto a transação o segura,
        # nenhum run novo é vinculado. Um run que só começa depois do commit baixa
        # a landing já sem este arquivo; um run vinculado a este upload encontra a
        # linha apagada e falha sem publicar. No SQLite dos testes é no-op.
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(31733)"))
        # O bloqueio da linha serializa a exclusão contra publicações concorrentes.
        upload = db.scalar(
            select(Upload).where(Upload.id == upload_id).with_for_update()
        )
        if upload is None:
            raise HTTPException(404, "Upload não encontrado")
        if upload.status not in ("rascunho", "em_revisao"):
            raise HTTPException(
                409, "O upload já foi processado e não pode ser excluído"
            )
        ativa = db.scalar(
            select(ExecucaoPipeline.id)
            .where(ExecucaoPipeline.status.in_(STATUS_ATIVOS))
            .limit(1)
        )
        if ativa is not None:
            raise HTTPException(
                409,
                "Há uma execução do pipeline em andamento; "
                "tente novamente ao fim do processamento",
            )
    except HTTPException:
        raise
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Não foi possível consultar o upload") from None

    caminho = upload.caminho_landing
    try:
        storage.remover_objeto(caminho)
    except storage.StorageError:
        raise HTTPException(
            502, "Não foi possível remover a planilha do armazenamento"
        ) from None

    try:
        db.add(
            Auditoria(
                usuario_id=usuario.id,
                acao="excluiu",
                entidade="upload",
                entidade_id=str(upload_id),
                detalhe={
                    "nome_arquivo": upload.nome_arquivo,
                    "tipo_dado": upload.tipo_dado,
                    "sha256": upload.hash_sha256,
                },
            )
        )
        # Execuções de um upload pendente são sempre terminais: ativas foram
        # bloqueadas acima. Saem junto com a linha por causa da FK.
        db.execute(
            delete(ExecucaoPipeline).where(ExecucaoPipeline.upload_id == upload_id)
        )
        db.delete(upload)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        # A planilha já saiu do Storage. Se o commit foi aplicado antes da queda,
        # está tudo certo; se não foi, o registro sem arquivo continua excluível —
        # remover um objeto inexistente não é erro.
        logger.error(
            "Confirmação da exclusão incerta; confira o upload %s e o objeto %s",
            upload_id,
            caminho,
        )
        raise HTTPException(
            503, "Não foi possível confirmar a exclusão do upload"
        ) from None
