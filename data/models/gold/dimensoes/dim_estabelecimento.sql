-- Meios de hospedagem que já informaram dados, com o nome mais recente.
-- CNPJ é de pessoa jurídica; nada daqui é publicado individualmente, só agregado.
select
    cnpj,
    arg_max(estabelecimento, periodo) as estabelecimento,
    min(periodo)                      as primeiro_periodo,
    max(periodo)                      as ultimo_periodo
from {{ ref('silver_hospedagem') }}
group by cnpj
