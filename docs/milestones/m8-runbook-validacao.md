# Validação do runbook — #47

Revisado em 16/10/2026 contra o código da main após #81. O guia distingue operações disponíveis
(Actions, pipeline, leitura e PDF por URL assinada) das ainda dependentes do M6 (login, envio
administrativo e espelhamento de relatórios). Não contém credenciais reais.

## Conferências

- Nomes, inputs, agendamento e artefatos conferidos em `pipeline.yml`, `migrar-banco.yml` e
  `infra-check.yml`.
- Fluxo de publicação e rollback conferido em `data/publish/publicar.py`.
- Formatos de planilha, precedência dos uploads e expansão de indicadores conferidos em
  `data/README.md`; o guia orienta alterar seed e cálculo, nunca inserir manualmente em serving.
- Localização das contas e secrets conferida no repositório; URLs de produção continuam
  pendentes. O guia não inventa contatos nem promete backups agendados.
- Documentação oficial de backups e changelog do Supabase consultados em 16/10/2026. Não há
  uso de ltree, btree_gist ou cifragem pgcrypto neste procedimento; o alerta de upgrade
  15.19/17.11 não exige alteração deste roteiro.

## Ensaio de restauração

Usado somente o PostgreSQL 17 TLS descartável da demonstração local da #44. Nenhuma conexão
ao Supabase ou banco da equipe. Procedimento equivalente ao apêndice:

1. `pg_dump -Fc -n app -n serving` da base `isolamento`.
2. `pg_restore --list` confirmou arquivo legível.
3. Criada outra base vazia, `isolamento_restore`.
4. `pg_restore --no-owner --no-acl --single-transaction --exit-on-error` terminou com código 0.
5. Consultas no destino retornaram **25 linhas** de série, versão
   **20261016204013-ae2e7279** e tabela `app.usuario` acessível (0 usuários nas fixtures).

O ensaio valida a sintaxe do dump/restore e a recuperação dos schemas e da versão em ambiente
controlado. Não valida cópia dos arquivos do Storage, permissões da hospedagem, conexão por
pg_service/pgpass da equipe, periodicidade de backups ou restauração de produção.

Referências oficiais:

- [Backups](https://supabase.com/docs/guides/platform/backups).
- [Backup e restore via CLI](https://supabase.com/docs/guides/platform/migrating-within-supabase/backup-restore).
- [Changelog](https://supabase.com/changelog).
