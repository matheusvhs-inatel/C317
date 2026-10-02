{# Usado com severity: warn na quarentena — o build passa, mas mostra quantas linhas foram barradas. #}
{% test tabela_vazia(model) %}
select * from {{ model }}
{% endtest %}
