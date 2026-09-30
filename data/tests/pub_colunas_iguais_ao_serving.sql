-- Contrato gold → serving: cada pub_* tem exatamente as colunas da tabela de serving
-- correspondente (docs/modelo-dados.md), na mesma ordem. Falha = o publisher (#9) quebraria.
-- Os refs abaixo só existem para o teste rodar depois das tabelas pub_* (ele lê o catálogo):
-- depends_on: {{ ref('pub_indicador') }} {{ ref('pub_serie') }} {{ ref('pub_resumo_cards') }} {{ ref('pub_versao') }}
with esperado(tabela, colunas) as (
    values
        ('pub_indicador',    'indicador_id,nome,unidade,descricao,fonte,metodologia,periodicidade'),
        ('pub_serie',        'indicador_id,periodo,setor,valor,fonte,atualizado_em'),
        ('pub_resumo_cards', 'indicador_id,valor_atual,variacao_pct,periodo_ref'),
        ('pub_versao',       'versao,gerado_em,linhas,checksum')
),

real as (
    select table_name as tabela, string_agg(column_name, ',' order by ordinal_position) as colunas
    from information_schema.columns
    where table_schema = 'gold' and table_name like 'pub\_%' escape '\'
    group by table_name
)

select e.tabela, e.colunas as esperado, r.colunas as encontrado
from esperado as e
left join real as r using (tabela)
where r.colunas is distinct from e.colunas
