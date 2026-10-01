from logging.config import fileConfig

from alembic import context

from config import settings
from database import Base, engine

if context.config.config_file_name:
    fileConfig(context.config.config_file_name)

# Usado pelo `alembic revision --autogenerate` quando houver models em models/.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Gera o SQL sem conectar no banco (`alembic upgrade head --sql`), útil para revisão."""
    context.configure(url=settings.sqlalchemy_url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Aplica as migrações no banco de DATABASE_URL, reaproveitando o engine da API."""
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
