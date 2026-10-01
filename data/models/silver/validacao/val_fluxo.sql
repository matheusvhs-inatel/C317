-- Converte e valida cada linha do bronze de fluxo de visitantes. _motivo NULL = linha válida.
with bruto as (
    {{ bronze_com_layout(ref('bronze_fluxo'), ['periodo', 'visitantes']) }}
),

convertido as (
    select
        *,
        {{ periodo_para_data('periodo') }} as periodo_data,
        {{ inteiro_br('visitantes') }}     as visitantes_int
    from bruto
)

select
    *,
    coalesce(
        {{ motivo_campo('periodo', 'periodo', 'periodo_data is not null') }},
        {{ motivo_campo('visitantes', 'visitantes', 'visitantes_int >= 0') }}
    ) as _motivo
from convertido
