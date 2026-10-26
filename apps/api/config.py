"""Configuração da API, lida de variáveis de ambiente ou do arquivo `.env`."""

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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

    # Supabase Storage, onde ficam os PDFs dos relatórios. A chave é de uso exclusivo do servidor.
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "c317"
    storage_reports_prefix: str = "relatorios/"
    relatorio_max_bytes: int = Field(
        default=10 * 1024 * 1024, ge=1, le=50 * 1024 * 1024
    )

    @field_validator("storage_reports_prefix")
    @classmethod
    def validar_prefixo_relatorios(cls, valor: str) -> str:
        partes = valor.strip("/").split("/")
        if any(not parte or parte in (".", "..") or "\\" in parte for parte in partes):
            raise ValueError("STORAGE_REPORTS_PREFIX deve indicar uma pasta válida")
        return "/".join(partes) + "/"

    # Sem chave configurada, só a autenticação fica indisponível; o portal segue público.
    jwt_secret: SecretStr = SecretStr("")
    jwt_expire_minutes: int = Field(default=30, ge=1, le=120)

    @field_validator("jwt_secret")
    @classmethod
    def validar_chave_jwt(cls, valor: SecretStr) -> SecretStr:
        chave = valor.get_secret_value()
        if chave and len(chave.encode("utf-8")) < 32:
            raise ValueError("JWT_SECRET deve ter pelo menos 32 bytes")
        return valor

    @property
    def sqlalchemy_url(self) -> str:
        """URL com o driver psycopg 3 explícito.

        O Supabase fornece a URL no formato `postgresql://`, que o SQLAlchemy associaria ao
        psycopg2. Fazemos a troca aqui para que o `.env` aceite a URL exatamente como copiada.
        """
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)


settings = Settings()
