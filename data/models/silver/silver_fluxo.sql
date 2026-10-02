-- Fluxo de visitantes por período.
select
    periodo_data            as periodo,
    visitantes_int          as visitantes,
    _arquivo,
    _hash,
    _upload_id,
    _ingerido_em
from {{ ref('val_fluxo') }}
where _motivo is null
qualify {{ mais_recente(['periodo_data']) }}
