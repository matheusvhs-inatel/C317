-- Cards do dashboard: último valor do total de cada indicador e a variação sobre o período
-- anterior com dado. Sem período anterior (ou anterior zero), a variação fica NULL.
with total as (
    select
        indicador_id,
        periodo,
        valor,
        lag(valor) over (partition by indicador_id order by periodo) as valor_anterior,
        row_number() over (partition by indicador_id order by periodo desc) as recencia
    from {{ ref('pub_serie') }}
    where setor = 'total'
)

select
    indicador_id,
    valor as valor_atual,
    round((valor - valor_anterior) / nullif(valor_anterior, 0) * 100, 1) as variacao_pct,
    periodo as periodo_ref
from total
where recencia = 1
