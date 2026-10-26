-- Carimbo da publicação. O checksum cobre tudo o que é publicado — série, catálogo de
-- indicadores e cards — exceto os carimbos de tempo (atualizado_em, gerado_em): mesmo conteúdo
-- dá o mesmo checksum, e qualquer mudança, inclusive só na fonte ou na metodologia de um
-- indicador, gera um checksum novo. É o que permite ao publisher pular uma publicação sem
-- risco de deixar metadado antigo no ar.
-- O publisher combina este checksum com o snapshot de app.relatorio antes de compará-lo
-- à versão pública: uma mudança apenas nos relatórios também precisa ser publicada.
with conteudo as (
    select 'indicador' as tabela, to_json(i)::varchar as registro
    from {{ ref('pub_indicador') }} as i

    union all
    select 'serie', to_json(s)::varchar
    from (select * exclude (atualizado_em) from {{ ref('pub_serie') }}) as s

    union all
    select 'resumo_card', to_json(c)::varchar
    from {{ ref('pub_resumo_cards') }} as c
)

select
    strftime(current_timestamp, '%Y%m%d%H%M%S') || '-' || left(checksum, 8) as versao,
    current_timestamp as gerado_em,
    linhas,
    checksum
from (
    select
        (select count(*) from {{ ref('pub_serie') }}) as linhas,
        md5(coalesce(string_agg(tabela || ':' || registro, ';' order by tabela, registro), '')) as checksum
    from conteudo
)
