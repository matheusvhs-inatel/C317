"""Seed mínimo em serving para a API e o front funcionarem antes do primeiro run do pipeline.

O catálogo de indicadores é o mesmo do seed data/seeds/indicadores.csv do dbt, e os valores são
os que o gold gera a partir dos mocks do #57 para os mesmos períodos. A fonte declara que os
dados são simulados. Na primeira publicação, o publisher (#9) substitui todo o conteúdo de
serving, incluindo estas linhas.

O seed só é aplicado com serving vazio. Se o pipeline já tiver publicado, a migração não insere
nada: o seed não se mistura com dados reais nem bate na chave primária e trava as migrações.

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

# Condição de todos os INSERTs. serving.versao é preenchida por último, então vale para a
# migração inteira; por ser SQL, também funciona no modo offline (`alembic upgrade --sql`).
SERVING_VAZIO = "NOT EXISTS (SELECT 1 FROM serving.versao)"

# O downgrade só remove o seed. Se houver alguma versão publicada pelo pipeline, nada é apagado.
SO_SEED = "NOT EXISTS (SELECT 1 FROM serving.versao WHERE versao <> 'seed')"


def upgrade() -> None:
    op.execute(f"""
        INSERT INTO serving.indicador
            (indicador_id, nome, unidade, descricao, fonte, metodologia, periodicidade)
        SELECT indicador_id, nome, unidade, descricao, '{FONTE}', metodologia, periodicidade
        FROM (VALUES
            ('ocupacao_media', 'Taxa de ocupação hoteleira', '%',
             'Ocupação média dos meios de hospedagem de Santa Rita do Sapucaí no período.',
             'Média das taxas de ocupação informadas, ponderada pelo número de leitos de cada estabelecimento.',
             'mensal'),
            ('leitos', 'Leitos disponíveis', 'leitos',
             'Total de leitos nos meios de hospedagem que informaram dados no período.',
             'Soma dos leitos informados pelos estabelecimentos no período.',
             'mensal'),
            ('meios_hospedagem', 'Meios de hospedagem informantes', 'estabelecimentos',
             'Quantidade de hotéis e pousadas que informaram dados no período.',
             'Contagem de CNPJs distintos com dados válidos no período.',
             'mensal'),
            ('empregos_turismo', 'Empregos formais no turismo', 'vínculos',
             'Vínculos formais de emprego nas atividades características do turismo.',
             'Soma dos vínculos nos CNAE das Atividades Características do Turismo (ACT/IBGE), '
             'por setor e no total.',
             'anual'),
            ('empresas_turismo', 'Empresas do turismo', 'empresas',
             'Empresas ativas nas atividades características do turismo.',
             'Soma das empresas ativas nos CNAE das Atividades Características do Turismo (ACT/IBGE), '
             'por setor e no total.',
             'anual'),
            ('visitantes', 'Fluxo de visitantes', 'visitantes',
             'Visitantes registrados no município no período.',
             'Total de visitantes informado no período.',
             'mensal')
        ) AS v (indicador_id, nome, unidade, descricao, metodologia, periodicidade)
        WHERE {SERVING_VAZIO}
    """)

    # Indicadores mensais: últimos três meses. Anuais: últimos dois anos. Só o setor 'total'.
    op.execute(f"""
        INSERT INTO serving.serie (indicador_id, periodo, setor, valor, fonte, atualizado_em)
        SELECT indicador_id, periodo::date, 'total', valor, '{FONTE}', now()
        FROM (VALUES
            ('ocupacao_media',   '2026-06-01', 63.6),
            ('ocupacao_media',   '2026-07-01', 70.1),
            ('ocupacao_media',   '2026-08-01', 79.7),
            ('leitos',           '2026-06-01', 862),
            ('leitos',           '2026-07-01', 772),
            ('leitos',           '2026-08-01', 905),
            ('meios_hospedagem', '2026-06-01', 17),
            ('meios_hospedagem', '2026-07-01', 15),
            ('meios_hospedagem', '2026-08-01', 19),
            ('visitantes',       '2026-06-01', 7618),
            ('visitantes',       '2026-07-01', 9047),
            ('visitantes',       '2026-08-01', 12241),
            ('empregos_turismo', '2024-01-01', 1008),
            ('empregos_turismo', '2025-01-01', 1042),
            ('empresas_turismo', '2024-01-01', 192),
            ('empresas_turismo', '2025-01-01', 201)
        ) AS v (indicador_id, periodo, valor)
        WHERE {SERVING_VAZIO}
    """)

    # Cards: valor do último período e variação sobre o anterior, a mesma regra do
    # pub_resumo_cards do gold.
    op.execute(f"""
        INSERT INTO serving.resumo_card (indicador_id, valor_atual, variacao_pct, periodo_ref)
        SELECT indicador_id, valor, round((valor - anterior) / nullif(anterior, 0) * 100, 1), periodo
        FROM (
            SELECT indicador_id, periodo, valor,
                   lag(valor) OVER (PARTITION BY indicador_id ORDER BY periodo) AS anterior,
                   row_number() OVER (PARTITION BY indicador_id ORDER BY periodo DESC) AS recencia
            FROM serving.serie
            WHERE setor = 'total'
        ) AS t
        WHERE recencia = 1 AND {SERVING_VAZIO}
    """)

    # Um relatório de exemplo para a listagem e o download (#11) terem o que devolver. O PDF
    # precisa existir no bucket em relatorios/exemplo.pdf; sem ele, o download responde 502.
    op.execute(f"""
        INSERT INTO serving.relatorio (id, numero, ano, titulo, resumo, tags, url_pdf)
        SELECT 1, 1, 2026, 'Relatório de exemplo', 'Relatório fictício para desenvolvimento.',
               '{{exemplo}}', 'relatorios/exemplo.pdf'
        WHERE {SERVING_VAZIO}
    """)

    # HAVING em vez de WHERE: com WHERE falso, o count(*) ainda devolveria uma linha (com 0).
    op.execute(f"""
        INSERT INTO serving.versao (versao, gerado_em, linhas, checksum)
        SELECT 'seed', now(), count(*), 'seed' FROM serving.serie
        HAVING {SERVING_VAZIO}
    """)


def downgrade() -> None:
    # Ordem por causa das FKs para serving.indicador; versao por último, porque é ela que
    # identifica se o conteúdo ainda é só o seed.
    for tabela in ("serie", "resumo_card", "relatorio", "indicador", "versao"):
        op.execute(f"DELETE FROM serving.{tabela} WHERE {SO_SEED}")
