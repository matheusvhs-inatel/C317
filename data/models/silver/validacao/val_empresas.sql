-- Converte e valida cada linha do bronze de empresas. _motivo NULL = linha válida.
with bruto as (
    {{ bronze_com_layout(ref('bronze_empresas'), ['periodo', 'cnae', 'empresas']) }}
),

convertido as (
    select
        *,
        {{ periodo_para_data('periodo') }} as periodo_data,
        {{ so_digitos('cnae') }}           as cnae_digitos,
        {{ numero_br('empresas') }}        as empresas_num
    from bruto
)

select
    *,
    coalesce(
        {{ motivo_campo('periodo', 'periodo', 'periodo_data is not null') }},
        {{ motivo_campo('cnae', 'cnae', 'length(cnae_digitos) between 2 and 7') }},
        {{ motivo_campo('empresas', 'empresas', 'empresas_num >= 0 and empresas_num = floor(empresas_num)') }}
    ) as _motivo
from convertido
