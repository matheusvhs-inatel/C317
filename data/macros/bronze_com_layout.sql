{#
  Seleciona do bronze as colunas do layout esperado de um tipo de dado. Coluna que não veio na
  planilha entra como NULL — a validação do silver transforma isso em quarentena com motivo
  ("<campo> vazio ou ausente") em vez de o pipeline quebrar com erro de coluna inexistente.

  Também monta `_registro`: o JSON da linha original, guardado na quarentena para o gestor ver
  exatamente o que foi recebido.
#}
{% macro bronze_com_layout(relacao, colunas) %}
{%- set existentes = [] -%}
{%- if execute -%}
    {%- for col in adapter.get_columns_in_relation(relacao) -%}
        {%- do existentes.append(col.name | lower) -%}
    {%- endfor -%}
{%- endif -%}
select
    {%- for col in colunas %}
    {% if col in existentes %}"{{ col }}"{% else %}null::varchar{% endif %} as {{ col }},
    {%- endfor %}
    to_json(struct_pack(
        {%- for col in colunas %}
        {{ col }} := {% if col in existentes %}"{{ col }}"{% else %}null::varchar{% endif %}{{ "," if not loop.last }}
        {%- endfor %}
    )) as _registro,
    _arquivo,
    _hash,
    _ingerido_em,
    _upload_id
from {{ relacao }}
{% endmacro %}
