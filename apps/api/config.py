"""Configuração da API, lida de variáveis de ambiente ou do arquivo `.env`."""

import re

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_RE_DONO_REPO = re.compile(r"^[A-Za-z0-9-]{1,39}$")
_RE_NOME_REPO = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_RE_WORKFLOW = re.compile(r"^[A-Za-z0-9._-]+\.(yml|yaml)$")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    # O padrão aponta para o Postgres local de desenvolvimento, para a API subir sem `.env`.
    database_url: str = "postgresql://postgres:postgres@localhost:5432/otsrs"

    # Origens autorizadas a chamar a API pelo navegador (front local em desenvolvimento).
    cors_origins: list[str] = ["http://localhost:3000"]
    # Regex opcional para origens variáveis, como os previews da Vercel de cada PR
    # (ex.: ^https://observatorio-turismo-[a-z0-9-]+\.vercel\.app$). Vazio = só a lista acima.
    cors_origin_regex: str | None = None

    # Supabase Storage: PDFs dos relatórios e planilhas da landing. A chave é de uso exclusivo do servidor.
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "c317"
    storage_reports_prefix: str = "relatorios/"
    relatorio_max_bytes: int = Field(
        default=10 * 1024 * 1024, ge=1, le=50 * 1024 * 1024
    )
    # Landing lida pelo pipeline (data/publish/montar_landing.py): <prefixo><tipo>/<id>__<nome>.csv
    storage_landing_prefix: str = "landing/"
    upload_max_bytes: int = Field(default=5 * 1024 * 1024, ge=1, le=50 * 1024 * 1024)

    @field_validator("storage_reports_prefix", "storage_landing_prefix")
    @classmethod
    def validar_prefixo_storage(cls, valor: str) -> str:
        partes = valor.strip("/").split("/")
        if any(not parte or parte in (".", "..") or "\\" in parte for parte in partes):
            raise ValueError("O prefixo do Storage deve indicar uma pasta válida")
        return "/".join(partes) + "/"

    # Sem chave configurada, só a autenticação fica indisponível; o portal segue público.
    jwt_secret: SecretStr = SecretStr("")
    jwt_expire_minutes: int = Field(default=30, ge=1, le=120)
    login_window_seconds: int = Field(default=900, ge=1, le=3600)
    login_origin_limit: int = Field(default=30, ge=1, le=1000)
    login_account_limit: int = Field(default=10, ge=1, le=100)
    # Vazio = ignora X-Forwarded-For. Só cadastrar redes comprovadas do proxy de entrada.
    login_trusted_proxies: list[str] = []

    @field_validator("login_trusted_proxies")
    @classmethod
    def validar_proxies(cls, valores: list[str]) -> list[str]:
        import ipaddress
        for valor in valores:
            rede = ipaddress.ip_network(valor)
            if rede.prefixlen == 0:
                raise ValueError("Não confiar na internet inteira como proxy")
        return valores

    @field_validator("jwt_secret")
    @classmethod
    def validar_chave_jwt(cls, valor: SecretStr) -> SecretStr:
        chave = valor.get_secret_value()
        if chave and len(chave.encode("utf-8")) < 32:
            raise ValueError("JWT_SECRET deve ter pelo menos 32 bytes")
        return valor

    # Disparo imediato do workflow do pipeline (issue #32). O token é um PAT
    # fine-grained restrito a este repositório, com "Actions: Read and write".
    # Vazio desabilita só o disparo: o cron do GitHub Actions segue reprocessando.
    gh_dispatch_token: SecretStr = SecretStr("")
    gh_dispatch_repo: str = "matheusvhs/C317"
    gh_dispatch_workflow: str = "pipeline.yml"
    gh_dispatch_ref: str = "main"

    @field_validator("gh_dispatch_repo")
    @classmethod
    def validar_repositorio(cls, valor: str) -> str:
        partes = valor.split("/")
        if (
            len(partes) != 2
            or not _RE_DONO_REPO.fullmatch(partes[0])
            or not _RE_NOME_REPO.fullmatch(partes[1])
        ):
            raise ValueError("GH_DISPATCH_REPO deve ter o formato dono/nome")
        return valor

    @field_validator("gh_dispatch_workflow")
    @classmethod
    def validar_workflow(cls, valor: str) -> str:
        # Só o nome do arquivo é aceito: caminho ou URL apontaria a chamada a outro alvo.
        if not _RE_WORKFLOW.fullmatch(valor):
            raise ValueError(
                "GH_DISPATCH_WORKFLOW deve ser o nome de um arquivo .yml/.yaml do repositório"
            )
        return valor

    @field_validator("gh_dispatch_ref")
    @classmethod
    def validar_ref(cls, valor: str) -> str:
        if not valor.strip() or any(ord(c) < 32 or ord(c) == 127 for c in valor):
            raise ValueError("GH_DISPATCH_REF deve ser um branch ou tag válido")
        return valor

    @property
    def sqlalchemy_url(self) -> str:
        """URL com o driver psycopg 3 explícito.

        O Supabase fornece a URL no formato `postgresql://`, que o SQLAlchemy associaria ao
        psycopg2. Fazemos a troca aqui para que o `.env` aceite a URL exatamente como copiada.
        """
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)


settings = Settings()
