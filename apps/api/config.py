"""Configuração da API, lida de variáveis de ambiente ou do arquivo `.env`."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # O padrão aponta para o Postgres local de desenvolvimento, para a API subir sem `.env`.
    database_url: str = "postgresql://postgres:postgres@localhost:5432/otsrs"

    # Origens autorizadas a chamar a API pelo navegador (front local em desenvolvimento).
    cors_origins: list[str] = ["http://localhost:3000"]

    # Supabase Storage, onde ficam os PDFs dos relatórios. A chave é de uso exclusivo do servidor.
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "c317"

    @property
    def sqlalchemy_url(self) -> str:
        """URL com o driver psycopg 3 explícito.

        O Supabase fornece a URL no formato `postgresql://`, que o SQLAlchemy associaria ao
        psycopg2. Fazemos a troca aqui para que o `.env` aceite a URL exatamente como copiada.
        """
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)


settings = Settings()
