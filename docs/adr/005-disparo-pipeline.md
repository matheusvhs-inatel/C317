# ADR-005: Disparo do pipeline por workflow_dispatch, com fallback ao cron

**Status:** Implementado; validação remota pendente
**Data:** 2026-10-27
**Relacionado:** ADR-001 (motor analítico) · issue #32 · contrato em
[`../contratos/admin-uploads-publicacao.md`](../contratos/admin-uploads-publicacao.md)

## Contexto

Depois que um upload passa pela validação (#30) e fica `em_revisao`, o operador
precisa pedir a publicação pelo painel. O pipeline roda só no GitHub Actions
(ADR-001); sem integração, a solicitação ficaria horas esperando o cron de 6h. É
preciso disparar o workflow na hora **sem** colocar o motor analítico no caminho
da requisição e sem depender de SDK ou servidor próprio.

## Decisão

`POST /api/v1/admin/uploads/{id}/publicar` grava `app.execucao_pipeline`
(`enfileirado`) + `app.auditoria` numa transação confirmada **antes** de qualquer
chamada externa, e só então faz um `POST` único ao endpoint
`/repos/{repo}/actions/workflows/{workflow}/dispatches` da API do GitHub, com
`inputs.upload_id` (o workflow já o aceita). A autenticação
usa um **PAT fine-grained** em `GITHUB_ACTIONS_TOKEN`, restrito a este
repositório, com "Actions: Read and write" — nunca o token amplo do `gh auth`.

Garantias do adapter (`services/github_actions.py`):

- sem SDK nem `httpx` em produção: `urllib`, timeout de 10 s, **sem retries**;
- **redirects bloqueados** — um 30x seguido levaria o Bearer a outro host;
- só HTTP 204 conta como sucesso; nenhum corpo de erro do GitHub é lido ou
  repassado (pode conter dados da requisição);
- qualquer falha vira `DispatchError` com mensagem genérica e sem o token.

Se o disparo falhar — inclusive timeout, em que o GitHub pode ter aceitado — a
execução permanece `enfileirado` e a resposta é 202 com `modo: "cron"` e aviso de
reprocessamento no próximo ciclo (~30 min). Importante: o cron **monta todos os
CSVs do landing no Storage**; ele não lê a fila nem atualiza o status da execução
(isso é da #33). Os dados publicam, mas a execução continua pendente até a
conciliação existir. **Não é SLA**: o agendador do Actions atrasa; por isso o
cron do workflow foi encurtado para `*/30` para o fallback ser aceitável.

Alternativas descartadas: repository_dispatch (menos específico e sem
`inputs` tipados), fila própria/worker (reintroduz runtime no caminho do site) e
`gh api` na API (exigiria instalar o CLI e um token de escopo maior no servidor).

## Resultados da validação local

Apenas testes simulados, sem rede e sem PostgreSQL real — o transporte HTTP é
stubado e o banco é SQLite (onde `FOR UPDATE` é no-op; só se confere que a SQL
emitida carrega a cláusula):

| Verificação | Resultado |
|---|---|
| `pytest tests/` em `apps/api` (execução inicial, antes do rework) | 75 passed, 8 skipped — 7 skips são testes pré-existentes que exigem Postgres descartável; 1 era um teste de lock depois removido |
| `pytest tests/test_publicacao_uploads.py` (resultado final) | 22 passed — 202 dispatch/cron, 401/403/404/409/422, auditoria+execução atômicas, rollback sem disparo, headers/URL/corpo do adapter, erros HTTP/timeout, token mascarado |
| `ruff --select E4,E7,E9,F,B` nos arquivos novos | sem ocorrências |
| `scripts/exportar_openapi.py --verificar` + `npm run api:tipos` + `tsc --noEmit` | contrato e tipos regenerados, typecheck limpo |

## Roteiro de validação remota (operador)

**Não** foi executado contra o GitHub real. O passo a passo remoto exige ambiente
integrado — API, Postgres e Storage do **mesmo** ambiente — porque o workflow lê
os CSVs do Storage e a API grava a execução no banco dele; um upload criado num
banco local não é visto pelo Actions do repositório. Os efeitos em `serving.*`
exigem aprovação explícita do operador antes de rodar.

1. Gerar PAT fine-grained selecionando **somente** `matheusvhs/C317`, permissão
   *Actions: Read and write*, expiração curta com rotação programada; configurar
   `GITHUB_ACTIONS_TOKEN` no ambiente integrado.
2. Confirmar que `pipeline.yml` está na `main` com `workflow_dispatch` e o input
   `upload_id` publicados.
3. No ambiente integrado, criar um upload `em_revisao` válido (via #30) e chamar
   o endpoint com JWT de editor.
4. Conferir em **Actions** um run de `pipeline.yml` cujo `inputs.upload_id` bate
   com o upload, e a execução `enfileirado` em `app.execucao_pipeline`.
5. Para a prova do fallback: repetir sem `GITHUB_ACTIONS_TOKEN`, confirmar 202
   `modo: "cron"` e **observar o run agendado seguinte** publicando os dados —
   sem afirmar status da execução reconciliado, que só vem com a #33.

## Consequências

- Um novo limite operacional: execução ativa (`enfileirado`/`executando`) impede
  nova solicitação do mesmo upload. A reconciliação de status ao fim do run é
  escopo da #33; até lá, execução abandonada exige correção manual.
- Token sem rotação deixa o disparo quebrando em silêncio — o fallback do cron
  mascara a falha; monitorar respostas `modo: "cron"`.
- Nenhuma migração foi criada: `app.upload` e `app.execucao_pipeline` já existiam
  na migração 0001; a API nunca escreve em `serving.*`.
- Pendências fora do escopo: validação remota acima, exercício do `FOR UPDATE`
  em PostgreSQL real (concorrência de duas sessões) e a integração visual da #31.
