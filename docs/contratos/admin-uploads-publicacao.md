# Publicação de uploads — UC10 / #32

Complementa o recebimento e a validação de uploads (#30) e a futura tela do painel
(#31). Não altera rotas públicas. O gatilho `workflow_dispatch` com `upload_id` já
existia em `pipeline.yml`; o cron do workflow foi ajustado em separado para
`*/30 * * * *`, para cobrir o fallback quando o disparo imediato falha.

## Solicitação

`POST /api/v1/admin/uploads/{upload_id}/publicar`, `Authorization: Bearer <JWT>`,
sem corpo. `admin` e `editor` podem solicitar. `upload_id` é inteiro positivo até
9223372036854775807.

Sucesso é sempre **202** com `Cache-Control: no-store`:

```json
{
  "execucao_id": 7,
  "upload_id": 3,
  "status": "enfileirado",
  "modo": "workflow_dispatch",
  "mensagem": "Solicitação de publicação aceita. ..."
}
```

O 202 confirma que a execução foi **enfileirada** em `app.execucao_pipeline`, nunca
que os dados já estão públicos. O campo `modo` diz como o pipeline será acionado:

| `modo` | Significado |
|---|---|
| `workflow_dispatch` | O GitHub Actions foi disparado na hora e deve recolher o upload em instantes |
| `cron` | O disparo imediato falhou (token ausente, erro ou timeout); os dados do upload seguem sendo reprocessados no próximo ciclo automático |

A `mensagem` já vem pronta para exibição e, no modo `cron`, avisa: *"Disparo
imediato indisponível. O upload permanece em revisão e será reprocessado no
próximo ciclo automático, previsto a cada 30 minutos."* A UI deve usar
`modo`/`mensagem` para avisar o usuário; a integração visual é escopo da #31.

Atenção ao significado do fallback: o cron do workflow **monta todos os CSVs do
landing no Storage** — ele não consulta `app.execucao_pipeline` nem atualiza o
status da execução, que permanece `enfileirado` até a conciliação da #33. Ou
seja, os dados publicam mesmo com `modo: "cron"`, mas o painel ainda mostrará a
execução como pendente até que a #33 exista.

Erros: 401 (sem sessão/expirada), 403 (papel insuficiente), 404 (upload
inexistente), 409 (upload fora de `em_revisao` **ou** já com execução
`enfileirado`/`executando`), 422 (identificador inválido), 503 (banco ou
confirmação indisponível). Os formatos constam no OpenAPI e nos tipos gerados.

## Concorrência e ordem de commit

1. A linha do upload é lida com `SELECT ... FOR UPDATE`: duas solicitações do
   mesmo upload serializam, e a segunda enxerga a execução já criada → 409.
2. O upload precisa estar `em_revisao` — estado em que a #30 o deixou após a
   validação de esquema. A API não revalida o arquivo nem toca suas linhas.
3. `execucao_pipeline(enfileirado)` e `auditoria(solicitou_publicacao)` são
   gravados na mesma transação e **confirmados antes** da chamada ao GitHub. O
   commit anterior impede disparo duplicado por concorrência: quem chega depois
   enxerga a execução ativa e recebe 409.
4. Só depois do commit o endpoint chama `workflow_dispatch` uma única vez. Falha
   nessa chamada **não** abre outra transação nem desfaz a fila — os dados seguem
   para o próximo ciclo do cron.

## Limites conhecidos

- **Execução ativa bloqueia novas solicitações** até que alguém a marque como
  terminal. Quem atualiza `status`/`run_id_gh`/`finalizado_em` ao fim do run é a
  reconciliação da #33 — sem ela, uma execução abandonada trava o upload. O cron
  atual não toca essa tabela: reprocessa os CSVs do landing e publica os dados,
  mas a execução fica `enfileirado` até a #33.
- **O fallback do cron é aproximado, não SLA**: o agendador do GitHub Actions
  atrasa ou suprime execuções; "a cada 30 minutos" é a configuração, não garantia.
- Em timeout ou resposta ambígua do GitHub não há retry: o disparo pode ter sido
  aceito, e repetir criaria run duplicado. O modo `cron` na resposta cobre o caso.
- Se a confirmação do commit se perder (503 incerto), o disparo não acontece e o
  operador deve conferir `app.execucao_pipeline` antes de tentar de novo.
- A serialização por `FOR UPDATE` foi conferida na SQL emitida, não exercitada
  contra um PostgreSQL real nesta entrega — os testes rodam em SQLite, onde a
  cláusula é no-op, e a concorrência observada é a da fila (409 na segunda
  solicitação).
