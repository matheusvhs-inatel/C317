"""Seed mínimo em serving para a API e o front funcionarem antes do primeiro run do pipeline.

O catálogo de indicadores é o mesmo do seed data/seeds/indicadores.csv do dbt, e a fonte declara
que os dados são simulados. Na primeira publicação, o publisher (#9) substitui todo o conteúdo
de serving, incluindo estas linhas.

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-01
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

FONTE = "Dados simulados para demonstração — Observatório do Turismo de SRS (SMCELT)"


def upgrade() -> None:
    op.execute(f"""
        INSERT INTO serving.indicador
            (indicador_id, nome, unidade, descricao, fonte, metodologia, periodicidade)
        VALUES
        ('ocupacao_media', 'Taxa de ocupação hoteleira', '%',
         'Ocupação média dos meios de hospedagem de Santa Rita do Sapucaí no período.', '{FONTE}',
         'Média das taxas de ocupação informadas, ponderada pelo número de leitos de cada estabelecimento.',
         'mensal'),
        ('leitos', 'Leitos disponíveis', 'leitos',
         'Total de leitos nos meios de hospedagem que informaram dados no período.', '{FONTE}',
         'Soma dos leitos informados pelos estabelecimentos no período.',
         'mensal'),
        ('meios_hospedagem', 'Meios de hospedagem informantes', 'estabelecimentos',
         'Quantidade de hotéis e pousadas que informaram dados no período.', '{FONTE}',
         'Contagem de CNPJs distintos com dados válidos no período.',
         'mensal'),
        ('empregos_turismo', 'Empregos formais no turismo', 'vínculos',
         'Vínculos formais de emprego nas atividades características do turismo.', '{FONTE}',
         'Soma dos vínculos nos CNAE das Atividades Características do Turismo (ACT/IBGE), por setor e no total.',
         'anual'),
        ('empresas_turismo', 'Empresas do turismo', 'empresas',
         'Empresas ativas nas atividades características do turismo.', '{FONTE}',
         'Soma das empresas ativas nos CNAE das Atividades Características do Turismo (ACT/IBGE), '
         'por setor e no total.',
         'anual'),
        ('visitantes', 'Fluxo de visitantes', 'visitantes',
         'Visitantes registrados no município no período.', '{FONTE}',
         'Total de visitantes informado no período.',
         'mensal')
    """)

    # Indicadores mensais: últimos três meses. Anuais: últimos dois anos. Só o setor 'total'.
    op.execute(f"""
        INSERT INTO serving.serie (indicador_id, periodo, setor, valor, fonte, atualizado_em)
        SELECT indicador_id, periodo::date, 'total', valor, '{FONTE}', now()
        FROM (VALUES
            ('ocupacao_media',   '2026-06-01', 58.4),
            ('ocupacao_media',   '2026-07-01', 61.2),
            ('ocupacao_media',   '2026-08-01', 64.7),
            ('leitos',           '2026-06-01', 820),
            ('leitos',           '2026-07-01', 820),
            ('leitos',           '2026-08-01', 835),
            ('meios_hospedagem', '2026-06-01', 41),
            ('meios_hospedagem', '2026-07-01', 41),
            ('meios_hospedagem', '2026-08-01', 42),
            ('visitantes',       '2026-06-01', 18500),
            ('visitantes',       '2026-07-01', 19200),
            ('visitantes',       '2026-08-01', 21400),
            ('empregos_turismo', '2024-01-01', 1310),
            ('empregos_turismo', '2025-01-01', 1385),
            ('empresas_turismo', '2024-01-01', 402),
            ('empresas_turismo', '2025-01-01', 418)
        ) AS s (indicador_id, periodo, valor)
    """)

    # Cards: valor do último período e variação sobre o anterior, a mesma regra do
    # pub_resumo_cards do gold.
    op.execute("""
        INSERT INTO serving.resumo_card (indicador_id, valor_atual, variacao_pct, periodo_ref)
        SELECT indicador_id, valor, round((valor - anterior) / nullif(anterior, 0) * 100, 1), periodo
        FROM (
            SELECT indicador_id, periodo, valor,
                   lag(valor) OVER (PARTITION BY indicador_id ORDER BY periodo) AS anterior,
                   row_number() OVER (PARTITION BY indicador_id ORDER BY periodo DESC) AS recencia
            FROM serving.serie
            WHERE setor = 'total'
        ) AS t
        WHERE recencia = 1
    """)

    # Um relatório de exemplo para a listagem e o download (#11) terem o que devolver.
    op.execute("""
        INSERT INTO serving.relatorio (id, numero, ano, titulo, resumo, tags, url_pdf) VALUES
        (1, 1, 2026, 'Relatório de exemplo', 'Relatório fictício para desenvolvimento.',
         '{exemplo}', 'relatorios/exemplo.pdf')
    """)

    op.execute("""
        INSERT INTO serving.versao (versao, gerado_em, linhas, checksum)
        SELECT 'seed', now(), count(*), 'seed' FROM serving.serie
    """)


def downgrade() -> None:
    # serving é sempre reconstruível pelo pipeline, então esvaziá-lo é seguro.
    op.execute("TRUNCATE serving.versao, serving.relatorio, serving.resumo_card, serving.serie, serving.indicador")
