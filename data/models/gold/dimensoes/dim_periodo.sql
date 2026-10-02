-- Todos os períodos com dado em qualquer tipo.
with periodos as (
    select periodo from {{ ref('silver_hospedagem') }}
    union select periodo from {{ ref('silver_emprego') }}
    union select periodo from {{ ref('silver_empresas') }}
    union select periodo from {{ ref('silver_fluxo') }}
)

select
    periodo,
    year(periodo)  as ano,
    month(periodo) as mes
from periodos
