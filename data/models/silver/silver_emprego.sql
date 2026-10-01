-- Vínculos de emprego por CNAE e período, com o setor turístico do CNAE.
select
    periodo_data                        as periodo,
    cnae_digitos                        as cnae,
    {{ setor_do_cnae('cnae_digitos') }} as setor,
    vinculos_int                        as vinculos,
    _arquivo,
    _hash,
    _upload_id,
    _ingerido_em
from {{ ref('val_emprego') }}
where _motivo is null
qualify {{ mais_recente(['periodo_data', 'cnae_digitos']) }}
