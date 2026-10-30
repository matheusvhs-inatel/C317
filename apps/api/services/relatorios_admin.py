"""Recebimento de PDF em app.*; a API nunca escreve no espelho público."""

import hashlib
import logging
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from config import settings
from models.relatorio import Auditoria, RelatorioAdministrativo
from models.usuario import Usuario
from schemas.relatorio import RelatorioEntrada
from services import storage

logger = logging.getLogger(__name__)
_pdf_slot = threading.BoundedSemaphore(1)


def ler_pdf(arquivo: UploadFile) -> bytes:
    conteudo = arquivo.file.read(settings.relatorio_max_bytes + 1)
    if len(conteudo) > settings.relatorio_max_bytes:
        raise HTTPException(413, "O PDF excede o tamanho permitido")
    if arquivo.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(415, "Envie um arquivo PDF")
    if not _pdf_slot.acquire(timeout=5):
        raise HTTPException(503, "Validação de PDF ocupada. Tente novamente.")
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf") as temporario:
            temporario.write(conteudo)
            temporario.flush()
            validacao = subprocess.run(
                [sys.executable, "-I", str(Path(__file__).resolve().parents[1] / "scripts/validar_pdf.py"), temporario.name],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=5, check=False,
            )
            if validacao.returncode:
                raise ValueError("PDF inválido ou limite de recursos excedido")
    except (ValueError, subprocess.TimeoutExpired, OSError):
        raise HTTPException(415, "Envie um PDF válido, com páginas e sem senha") from None
    finally:
        _pdf_slot.release()
    return conteudo


def _compensar_storage(caminho: str) -> None:
    try:
        storage.remover_pdf(caminho)
    except storage.StorageError:
        logger.error("PDF órfão pendente de conciliação: %s", caminho)


def receber(
    db: Session, usuario: Usuario, dados: RelatorioEntrada, conteudo: bytes
) -> int:
    caminho = f"{settings.storage_reports_prefix}{uuid4().hex}.pdf"
    relatorio = RelatorioAdministrativo(
        numero=dados.numero,
        ano=dados.ano,
        titulo=dados.titulo,
        resumo=dados.resumo,
        tags=dados.tags,
        url_pdf=caminho,
        publicado_por=usuario.id,
    )
    db.add(relatorio)
    try:
        # Reserva (ano, número) no banco antes de gravar o objeto, inclusive sob concorrência.
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "Já existe um relatório com esse número e ano"
        ) from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Não foi possível registrar o relatório") from None

    relatorio_id = relatorio.id
    try:
        storage.gravar_pdf(caminho, conteudo)
    except storage.StorageError:
        db.rollback()
        # Em timeout o Storage pode ter criado o objeto. Não presumir que a gravação falhou.
        logger.error(
            "Confira eventual objeto sem registro após falha de envio: %s", caminho
        )
        raise HTTPException(502, "Não foi possível armazenar o PDF") from None

    try:
        db.add(
            Auditoria(
                usuario_id=usuario.id,
                acao="recebeu",
                entidade="relatorio",
                entidade_id=str(relatorio_id),
                detalhe={
                    "numero": dados.numero,
                    "ano": dados.ano,
                    "sha256": hashlib.sha256(conteudo).hexdigest(),
                    "bytes": len(conteudo),
                    # Snapshot da autoria: preservada mesmo se o cadastro mudar.
                    "autor": {"nome": usuario.nome, "email": usuario.email},
                },
            )
        )
        db.flush()
    except SQLAlchemyError:
        db.rollback()
        _compensar_storage(caminho)
        raise HTTPException(503, "Não foi possível registrar a auditoria") from None

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        # Uma queda na confirmação do commit pode ocorrer depois de ele ter sido aplicado.
        # Preservar o PDF evita apagar um arquivo que já tem registro confirmado no banco.
        logger.error(
            "Confirmação do recebimento incerta; confira o relatório %s e o objeto %s",
            relatorio_id,
            caminho,
        )
        raise HTTPException(
            503, "Não foi possível confirmar o recebimento do relatório"
        ) from None
    return relatorio_id
