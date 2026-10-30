"""Limite compartilhado de login, sem armazenar e-mails ou IPs."""

from alembic import op

revision = "0003_login_limits"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""CREATE TABLE app.login_limits (
        key varchar(64) PRIMARY KEY,
        attempts integer NOT NULL CHECK (attempts > 0),
        resets_at bigint NOT NULL
    )""")
    op.execute(
        "CREATE INDEX ix_login_limits_resets_at ON app.login_limits (resets_at)"
    )


def downgrade():
    op.execute("DROP TABLE app.login_limits")
