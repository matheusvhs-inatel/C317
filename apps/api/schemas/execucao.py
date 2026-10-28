from datetime import datetime
from typing import Literal

from pydantic import BaseModel

StatusExecucao = Literal["enfileirado", "executando", "sucesso", "falha"]


class ExecucaoPipeline(BaseModel):
    id: int
    upload_id: int | None
    run_id_gh: str | None
    run_attempt: int
    status: StatusExecucao
    iniciado_em: datetime
    finalizado_em: datetime | None
    log_url: str | None
    log_resumo: str | None
    linhas_aceitas: int
    linhas_rejeitadas: int
    versao_publicada: str | None
