{#
  Conversões usadas pelo silver sobre as colunas-texto do bronze. Todas devolvem NULL em vez de
  falhar: quem decide se o NULL vira quarentena é a validação de cada modelo.
#}

{# Número em formato brasileiro ("1.234,5", "4.200") ou simples ("61.5", "72").
   Com vírgula, ponto é milhar. Sem vírgula, ponto seguido de grupos de exatamente 3 dígitos
   também é milhar ("4.200" = 4200); qualquer outro ponto é decimal ("61.5"). #}
{% macro numero_br(coluna) -%}
    case
        when contains(trim({{ coluna }}), ',')
            then try_cast(replace(replace(trim({{ coluna }}), '.', ''), ',', '.') as double)
        when regexp_full_match(trim({{ coluna }}), '-?\d{1,3}(\.\d{3})+')
            then try_cast(replace(trim({{ coluna }}), '.', '') as double)
        else try_cast(trim({{ coluna }}) as double)
    end
{%- endmacro %}

{# Contagem já no tipo de destino (INTEGER): NULL se não for número inteiro ou se não couber em
   INTEGER. Validar sobre este valor garante que o silver nunca falha no cast — o que não cabe
   vai para a quarentena em vez de derrubar o build. #}
{% macro inteiro_br(coluna) -%}
    case
        when {{ numero_br(coluna) }} = floor({{ numero_br(coluna) }})
            then try_cast({{ numero_br(coluna) }} as integer)
    end
{%- endmacro %}

{# Período mensal ("2025-01", "2025/1", "01/2025") ou anual ("2025") → primeiro dia do período. #}
{% macro periodo_para_data(coluna) -%}
    coalesce(
        try_strptime(trim({{ coluna }}), ['%Y-%m', '%Y/%m', '%m/%Y']),
        try_strptime(trim({{ coluna }}), '%Y')
    )::date
{%- endmacro %}

{# Mantém só os dígitos: CNPJ e CNAE chegam com ou sem pontuação. #}
{% macro so_digitos(coluna) -%}
    nullif(regexp_replace(coalesce({{ coluna }}, ''), '\D', '', 'g'), '')
{%- endmacro %}

{# Mensagem de quarentena para um campo obrigatório: distingue vazio de inválido e mostra o
   valor recebido, para o gestor saber o que corrigir na planilha. #}
{% macro motivo_campo(bruto, nome, regra) -%}
    case
        when nullif(trim({{ bruto }}), '') is null then '{{ nome }} vazio ou ausente'
        {#- coalesce: regra NULL (conversão falhou) também é inválida #}
        when not coalesce({{ regra }}, false) then '{{ nome }} inválido: "' || trim({{ bruto }}) || '"'
    end
{%- endmacro %}

{# Setor turístico do CNAE pelo prefixo mais longo do seed cnae_setor; NULL = fora do turismo. #}
{% macro setor_do_cnae(cnae) -%}
    (
        select s.setor
        from {{ ref('cnae_setor') }} as s
        where starts_with({{ cnae }}, s.cnae_prefixo)
        order by length(s.cnae_prefixo) desc
        limit 1
    )
{%- endmacro %}

{# Deduplicação pela chave natural: upload mais recente vence o anterior e o dado histórico
   digitalizado (sem upload). Entre arquivos históricos, o de nome maior — determinístico. #}
{% macro mais_recente(chave) -%}
    row_number() over (
        partition by {{ chave | join(', ') }}
        order by _upload_id desc nulls last, _arquivo desc
    ) = 1
{%- endmacro %}
