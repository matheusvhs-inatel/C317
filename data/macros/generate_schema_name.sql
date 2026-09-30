{#
  Usa o `+schema` do modelo como nome final (bronze, silver, gold), sem o prefixo
  `main_` que o dbt coloca por padrão. As camadas do medalhão são nomes de schema estáveis.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name is not none else target.schema }}
{%- endmacro %}
