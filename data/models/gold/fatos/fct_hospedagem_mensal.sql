select
    periodo,
    cnpj,
    leitos,
    ocupacao_pct,
    leitos * ocupacao_pct / 100 as leitos_ocupados
from {{ ref('silver_hospedagem') }}
