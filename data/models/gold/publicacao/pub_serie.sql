-- Série de todos os indicadores em formato longo: uma linha por indicador × período × setor.
-- Casa 1:1 com serving.serie. Para publicar um indicador novo, acrescente um bloco ao union e
-- a linha correspondente no seed indicadores — sem tocar em API nem front-end.
with calculos as (

    -- Ocupação só existe onde há leitos. Estabelecimento com 0 leitos (fechado para reforma, por
    -- exemplo) é dado válido e conta em leitos e meios_hospedagem, mas um período em que todos os
    -- informantes têm 0 leitos fica sem ponto de ocupação, em vez de publicar NULL.
    select
        'ocupacao_media' as indicador_id, periodo, 'total' as setor,
        round(sum(leitos_ocupados) / sum(leitos) * 100, 2) as valor
    from {{ ref('fct_hospedagem_mensal') }}
    group by periodo
    having sum(leitos) > 0

    union all
    select 'leitos', periodo, 'total', sum(leitos)
    from {{ ref('fct_hospedagem_mensal') }}
    group by periodo

    union all
    select 'meios_hospedagem', periodo, 'total', count(distinct cnpj)
    from {{ ref('fct_hospedagem_mensal') }}
    group by periodo

    union all
    select 'empregos_turismo', periodo, setor, vinculos
    from {{ ref('fct_emprego_setor') }}

    union all
    select 'empregos_turismo', periodo, 'total', sum(vinculos)
    from {{ ref('fct_emprego_setor') }}
    group by periodo

    union all
    select 'empresas_turismo', periodo, setor, empresas
    from {{ ref('fct_empresas_setor') }}

    union all
    select 'empresas_turismo', periodo, 'total', sum(empresas)
    from {{ ref('fct_empresas_setor') }}
    group by periodo

    union all
    select 'visitantes', periodo, 'total', visitantes
    from {{ ref('fct_fluxo_visitantes') }}

)

select
    c.indicador_id,
    c.periodo,
    c.setor,
    c.valor::double   as valor,
    i.fonte,
    current_timestamp as atualizado_em
from calculos as c
join {{ ref('pub_indicador') }} as i using (indicador_id)
