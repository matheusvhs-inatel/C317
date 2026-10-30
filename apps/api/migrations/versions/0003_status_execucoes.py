"""Adicione métricas e identificação da tentativa às execuções (UC11)."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE app.execucao_pipeline
            ADD COLUMN run_attempt integer NOT NULL DEFAULT 1 CHECK (run_attempt > 0),
            ADD COLUMN linhas_aceitas integer NOT NULL DEFAULT 0 CHECK (linhas_aceitas >= 0),
            ADD COLUMN linhas_rejeitadas integer NOT NULL DEFAULT 0 CHECK (linhas_rejeitadas >= 0),
            ADD COLUMN log_resumo text
    """)
    op.execute("""CREATE UNIQUE INDEX uq_execucao_run_tentativa
        ON app.execucao_pipeline (run_id_gh, run_attempt) WHERE run_id_gh IS NOT NULL""")
    op.execute("""CREATE INDEX ix_execucao_iniciado_em
        ON app.execucao_pipeline (iniciado_em DESC, id DESC)""")


def downgrade() -> None:
    op.execute("DROP INDEX app.ix_execucao_iniciado_em")
    op.execute("DROP INDEX app.uq_execucao_run_tentativa")
    op.execute("""ALTER TABLE app.execucao_pipeline
        DROP COLUMN log_resumo, DROP COLUMN linhas_rejeitadas,
        DROP COLUMN linhas_aceitas, DROP COLUMN run_attempt""")
