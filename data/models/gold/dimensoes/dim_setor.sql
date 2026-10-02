-- Setores do turismo com o nome de exibição; 'total' agrega todos.
select setor, nome
from {{ ref('setores') }}
