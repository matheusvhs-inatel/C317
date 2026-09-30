-- Converte e valida cada linha do bronze de fluxo de visitantes. _motivo NULL = linha válida.
with bruto as (
    {{ bronze_com_layout(ref('bronze_fluxo'), ['periodo', 'visitantes']) }}
),

convertido as (
    select
        *,
        {{ periodo_para_data('periodo') }} as periodo_data,
        {{ numero_br('visitantes') }}      as visitantes_num
    from bruto
)

select
    *,
    coalesce(
        {{ motivo_campo('periodo', 'periodo', 'periodo_data is not null') }},
        {{ motivo_campo('visitantes', 'visitantes', 'visitantes_num >= 0 and visitantes_num = floor(visitantes_num)') }}
    ) as _motivo
from convertido
