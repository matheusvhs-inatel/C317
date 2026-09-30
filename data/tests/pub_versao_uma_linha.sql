-- O publisher lê um único carimbo por execução.
select count(*) as linhas from {{ ref('pub_versao') }} having count(*) <> 1
