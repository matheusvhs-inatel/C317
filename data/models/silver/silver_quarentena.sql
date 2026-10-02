-- Linhas barradas na validação, com o motivo e o registro original. Alimenta
-- app.upload.linhas_rejeitadas e o detalhe de falha no painel (M6).
{% set tipos = ['hospedagem', 'emprego', 'empresas', 'fluxo'] %}
{% for tipo in tipos %}
select
    '{{ tipo }}' as tipo,
    _motivo      as motivo,
    _registro    as registro,
    _arquivo,
    _hash,
    _upload_id,
    _ingerido_em
from {{ ref('val_' ~ tipo) }}
where _motivo is not null
{% if not loop.last %}union all{% endif %}
{% endfor %}
