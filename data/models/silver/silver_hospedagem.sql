-- Hospedagem mensal por estabelecimento: tipada, validada e deduplicada.
select
    periodo_data          as periodo,
    cnpj_digitos          as cnpj,
    trim(estabelecimento) as estabelecimento,
    leitos_num::integer   as leitos,
    ocupacao_num          as ocupacao_pct,
    _arquivo,
    _hash,
    _upload_id,
    _ingerido_em
from {{ ref('val_hospedagem') }}
where _motivo is null
qualify {{ mais_recente(['periodo_data', 'cnpj_digitos']) }}
