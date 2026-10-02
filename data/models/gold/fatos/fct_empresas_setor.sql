-- Só CNAE do turismo: o que não casou com o seed cnae_setor fica de fora.
select periodo, setor, sum(empresas) as empresas
from {{ ref('silver_empresas') }}
where setor is not null
group by periodo, setor
