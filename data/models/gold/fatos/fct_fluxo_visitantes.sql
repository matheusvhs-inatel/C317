select periodo, visitantes
from {{ ref('silver_fluxo') }}
