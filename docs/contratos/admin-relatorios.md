# Formulário de relatórios — #35 (draft)

Parte de frontend preparada por Fernando para integrar com Guilherme. A tarefa é compartilhada.
Não cria rotas públicas de escrita, login alternativo ou gravação direta em `serving`.

`PublicarRelatorio` recebe o adaptador `criarRelatoriosAdminApi(() => token)`, criado com
useMemo dentro do layout autenticado da #29. O token vem da sessão do painel (#28/#29),
sem localStorage e sem chaves do Supabase no navegador. Sem token, não envia requisição.

## Contrato proposto para o backend

`POST /api/v1/admin/relatorios`, Authorization Bearer, multipart:

| Campo | Formato |
|---|---|
| `numero`, `ano` | Inteiros; número positivo e ano entre 1900 e 2100 |
| `titulo`, `resumo` | Texto; título obrigatório, resumo opcional |
| `tags` | String JSON com array de temas, sem vazios/repetições |
| `arquivo` | PDF |

Resposta 2xx com `{id: number}` indica recebimento, não a conclusão do publisher. O frontend
trata 401/403, 409 (ano/número repetido), 413, 415, 422 e falha do serviço, preservando os
campos quando o envio falha. Bloqueia envios repetidos enquanto aguarda resposta.

## Integração ainda necessária

- #28/#29: sessão JWT e montagem dentro da rota protegida do painel.
- Backend da #35: validar conteúdo/tamanho do PDF, autorização e metadados, gravar no bucket
  privado e em `app.relatorio` com auditoria. Validar unicidade também no banco.
- Publisher: espelhar `app.relatorio` em `serving.relatorio` de modo transacional e incluir
  metadados dos relatórios no checksum. Hoje um pipeline sem mudanças nos indicadores pode
  pular a publicação; incluir o relatório deve invalidar esse checksum também.
- Conferir o contrato final no OpenAPI e testar upload → publicação → listagem → download real.

Esta PR entrega somente o formulário e o adaptador proposto. Não fecha a #35 nem torna
disponível uma publicação administrativa enquanto essas dependências não forem integradas.
