-- Carimbo da publicação. O checksum ignora atualizado_em: mesmos dados → mesmo checksum,
-- o que permite ao publisher não republicar quando nada mudou.
with serie as (
    select
        count(*) as linhas,
        md5(coalesce(string_agg(
            indicador_id || '|' || periodo || '|' || setor || '|' || coalesce(valor::varchar, ''),
            ';' order by indicador_id, periodo, setor
        ), '')) as checksum
    from {{ ref('pub_serie') }}
)

select
    strftime(current_timestamp, '%Y%m%d%H%M%S') || '-' || left(checksum, 8) as versao,
    current_timestamp as gerado_em,
    linhas,
    checksum
from serie
