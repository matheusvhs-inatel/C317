-- Catálogo publicado = seed indicadores. Indicador novo: uma linha no seed + o cálculo em pub_serie.
select indicador_id, nome, unidade, descricao, fonte, metodologia, periodicidade
from {{ ref('indicadores') }}
