{#
  Bronze = cópia fiel dos CSVs de `<landing_path>/<tipo>/*.csv`, sem nenhuma correção.

  - Todas as colunas entram como texto (all_varchar): tipar e limpar é trabalho do silver.
    Assim um valor malformado nunca derruba a ingestão nem se perde no caminho.
  - union_by_name: arquivos do mesmo tipo com colunas diferentes (layout que mudou entre
    anos) convivem; a coluna ausente vira NULL.
  - _hash é o SHA-256 dos bytes do arquivo, o mesmo que a API grava em app.upload.hash_sha256.
  - _upload_id vem do prefixo do nome do arquivo (`<upload_id>__nome.csv`), convenção da API
    ao gravar na landing. Dados históricos digitalizados não têm upload: ficam NULL.

  Sem arquivos para o tipo, devolve uma tabela vazia com as colunas de metadados, para o
  pipeline não quebrar enquanto um tipo ainda não tem dado.
#}
{% macro bronze_de_landing(tipo) %}
{%- set padrao = var('landing_path') ~ '/' ~ tipo ~ '/*.csv' -%}
{%- set tem_arquivos = true -%}
{%- if execute -%}
    {%- set contagem = run_query("select count(*) from glob('" ~ padrao ~ "')") -%}
    {%- set tem_arquivos = contagem.columns[0].values()[0] > 0 -%}
{%- endif -%}

{%- if tem_arquivos %}
with arquivos as (
    select filename as _arquivo, sha256(content) as _hash
    from read_blob('{{ padrao }}')
)

select
    csv.* exclude (filename),
    csv.filename                                                          as _arquivo,
    arquivos._hash,
    current_timestamp                                                     as _ingerido_em,
    try_cast(regexp_extract(parse_filename(csv.filename), '^(\d+)__', 1) as bigint) as _upload_id
from read_csv(
    '{{ padrao }}',
    all_varchar = true,
    union_by_name = true,
    filename = true,
    encoding = '{{ var("csv_encoding") }}'
) as csv
join arquivos on arquivos._arquivo = csv.filename
{%- else %}
select
    null::varchar     as _arquivo,
    null::varchar     as _hash,
    null::timestamptz as _ingerido_em,
    null::bigint      as _upload_id
where false
{%- endif %}
{% endmacro %}
