-- Converte e valida cada linha do bronze de emprego. _motivo NULL = linha válida.
with bruto as (
    {{ bronze_com_layout(ref('bronze_emprego'), ['periodo', 'cnae', 'vinculos']) }}
),

convertido as (
    select
        *,
        {{ periodo_para_data('periodo') }} as periodo_data,
        {{ so_digitos('cnae') }}           as cnae_digitos,
        {{ numero_br('vinculos') }}        as vinculos_num
    from bruto
)

select
    *,
    coalesce(
        {{ motivo_campo('periodo', 'periodo', 'periodo_data is not null') }},
        {{ motivo_campo('cnae', 'cnae', 'length(cnae_digitos) between 2 and 7') }},
        {{ motivo_campo('vinculos', 'vinculos', 'vinculos_num >= 0 and vinculos_num = floor(vinculos_num)') }}
    ) as _motivo
from convertido
