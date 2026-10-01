"""Schemas app e serving, conforme o DDL de docs/modelo-dados.md.

As tabelas da fase 2 (app.estabelecimento e app.submissao) ficam para uma migração própria.
Não há FK entre app e serving: os dois schemas têm ciclos de vida independentes, e serving é
reconstruído pelo publisher a cada publicação.

Revision ID: 0001
Revises:
Create Date: 2026-10-01
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS app")
    op.execute("CREATE SCHEMA IF NOT EXISTS serving")

    # ------------------------------------------------------------ app (OLTP)
    op.execute("""
        CREATE TABLE app.usuario (
            id          bigserial PRIMARY KEY,
            nome        text        NOT NULL,
            email       text        NOT NULL UNIQUE,
            senha_hash  text        NOT NULL,                -- Argon2
            papel       text        NOT NULL DEFAULT 'editor'
                        CHECK (papel IN ('admin', 'editor')),
            ativo       boolean     NOT NULL DEFAULT true,
            criado_em   timestamptz NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE app.upload (
            id                bigserial PRIMARY KEY,
            usuario_id        bigint      NOT NULL REFERENCES app.usuario (id),
            nome_arquivo      text        NOT NULL,
            caminho_landing   text        NOT NULL,
            hash_sha256       text        NOT NULL UNIQUE,   -- evita reenvio do mesmo arquivo
            tipo_dado         text        NOT NULL
                              CHECK (tipo_dado IN ('hospedagem', 'emprego', 'empresas', 'fluxo')),
            status            text        NOT NULL DEFAULT 'rascunho'
                              CHECK (status IN ('rascunho', 'em_revisao', 'publicado', 'rejeitado')),
            linhas_aceitas    integer     NOT NULL DEFAULT 0,
            linhas_rejeitadas integer     NOT NULL DEFAULT 0,
            enviado_em        timestamptz NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE app.execucao_pipeline (
            id               bigserial PRIMARY KEY,
            upload_id        bigint      REFERENCES app.upload (id),
            run_id_gh        text,                            -- id do run no GitHub Actions
            status           text        NOT NULL DEFAULT 'enfileirado'
                             CHECK (status IN ('enfileirado', 'executando', 'sucesso', 'falha')),
            iniciado_em      timestamptz NOT NULL DEFAULT now(),
            finalizado_em    timestamptz,
            log_url          text,
            versao_publicada text                             -- casa com serving.versao.versao (sem FK)
        )
    """)

    op.execute("""
        CREATE TABLE app.relatorio (
            id            bigserial PRIMARY KEY,
            numero        integer     NOT NULL,
            ano           integer     NOT NULL,
            titulo        text        NOT NULL,
            resumo        text,
            tags          text[]      NOT NULL DEFAULT '{}',
            url_pdf       text        NOT NULL,
            publicado_por bigint      REFERENCES app.usuario (id),
            publicado_em  timestamptz NOT NULL DEFAULT now(),
            UNIQUE (ano, numero)
        )
    """)

    op.execute("""
        CREATE TABLE app.auditoria (
            id          bigserial PRIMARY KEY,
            usuario_id  bigint      REFERENCES app.usuario (id),
            acao        text        NOT NULL,                -- publicou, rejeitou, editou...
            entidade    text        NOT NULL,                -- upload, relatorio, submissao
            entidade_id text        NOT NULL,
            detalhe     jsonb       NOT NULL DEFAULT '{}',
            ocorrido_em timestamptz NOT NULL DEFAULT now()
        )
    """)

    # ------------------------------------------------------------ serving (gold)
    # As colunas casam 1:1, na mesma ordem, com as tabelas pub_* do gold; o teste
    # data/tests/pub_colunas_iguais_ao_serving.sql falha se os dois lados divergirem.
    op.execute("""
        CREATE TABLE serving.indicador (
            indicador_id  text PRIMARY KEY,
            nome          text NOT NULL,
            unidade       text NOT NULL,
            descricao     text,
            fonte         text NOT NULL,
            metodologia   text,
            periodicidade text NOT NULL
        )
    """)

    op.execute("""
        CREATE TABLE serving.serie (
            indicador_id  text        NOT NULL REFERENCES serving.indicador (indicador_id),
            periodo       date        NOT NULL,
            setor         text        NOT NULL DEFAULT 'total',
            valor         numeric,
            fonte         text        NOT NULL,
            atualizado_em timestamptz NOT NULL,
            PRIMARY KEY (indicador_id, periodo, setor)
        )
    """)

    op.execute("""
        CREATE TABLE serving.resumo_card (
            indicador_id text PRIMARY KEY REFERENCES serving.indicador (indicador_id),
            valor_atual  numeric,
            variacao_pct numeric,
            periodo_ref  date
        )
    """)

    op.execute("""
        CREATE TABLE serving.relatorio (
            id      bigint PRIMARY KEY,                       -- espelho de app.relatorio.id (sem FK)
            numero  integer NOT NULL,
            ano     integer NOT NULL,
            titulo  text    NOT NULL,
            resumo  text,
            tags    text[]  NOT NULL DEFAULT '{}',
            url_pdf text    NOT NULL
        )
    """)

    op.execute("""
        CREATE TABLE serving.versao (
            versao     text PRIMARY KEY,
            gerado_em  timestamptz NOT NULL,
            linhas     bigint      NOT NULL,
            checksum   text        NOT NULL
        )
    """)

    # serving.serie dispensa índice próprio: a PK (indicador_id, periodo, setor) já atende às
    # consultas por indicador e período.
    op.execute("CREATE INDEX ix_upload_status_enviado ON app.upload (status, enviado_em DESC)")

    # O Alembic cria alembic_version no schema public, que o Supabase expõe na API REST com
    # permissão total para os papéis anon e authenticated. RLS sem nenhuma policy bloqueia esses
    # papéis; a API e o Alembic conectam como dono da tabela e não são afetados.
    op.execute("ALTER TABLE alembic_version ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    # Ordem inversa por causa das FKs. Sem CASCADE de propósito: se alguém tiver criado outro
    # objeto nesses schemas, o downgrade falha em vez de apagá-lo junto.
    for tabela in ("versao", "relatorio", "resumo_card", "serie", "indicador"):
        op.execute(f"DROP TABLE serving.{tabela}")
    for tabela in ("auditoria", "relatorio", "execucao_pipeline", "upload", "usuario"):
        op.execute(f"DROP TABLE app.{tabela}")
    op.execute("DROP SCHEMA serving")
    op.execute("DROP SCHEMA app")
