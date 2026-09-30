-- Converte e valida cada linha do bronze de hospedagem. _motivo NULL = linha válida.
with bruto as (
    {{ bronze_com_layout(ref('bronze_hospedagem'), ['periodo', 'cnpj', 'estabelecimento', 'leitos', 'ocupacao_pct']) }}
),

convertido as (
    select
        *,
        {{ periodo_para_data('periodo') }} as periodo_data,
        {{ so_digitos('cnpj') }}           as cnpj_digitos,
        {{ numero_br('leitos') }}          as leitos_num,
        {{ numero_br('ocupacao_pct') }}    as ocupacao_num
    from bruto
)

select
    *,
    coalesce(
        {{ motivo_campo('periodo', 'periodo', 'periodo_data is not null') }},
        {{ motivo_campo('cnpj', 'cnpj', 'length(cnpj_digitos) = 14') }},
        {{ motivo_campo('estabelecimento', 'estabelecimento', 'true') }},
        {{ motivo_campo('leitos', 'leitos', 'leitos_num >= 0 and leitos_num = floor(leitos_num)') }},
        {{ motivo_campo('ocupacao_pct', 'ocupacao_pct', 'ocupacao_num between 0 and 100') }}
    ) as _motivo
from convertido
