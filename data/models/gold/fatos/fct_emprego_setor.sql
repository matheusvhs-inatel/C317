-- Só CNAE do turismo: o que não casou com o seed cnae_setor fica de fora.
select periodo, setor, sum(vinculos) as vinculos
from {{ ref('silver_emprego') }}
where setor is not null
group by periodo, setor
