# ADR-003: Publicação gold → serving em transação única

**Status:** Aceito
**Data:** 2026-10-02
**Relacionado:** ADR-001 (motor analítico) · spike 2 de `docs/arquitetura.md` §12 · issues #9 e #12

## Contexto

O site lê só de `serving.*` no Postgres. O plano analítico (dbt + DuckDB no GitHub Actions)
precisa substituir esse conteúdo a cada execução sem que o site veja um estado intermediário e
sem que uma falha no meio deixe o portal sem dados — "o site continua no ar servindo a última
versão publicada" é o princípio central da arquitetura.

## Decisão

O publisher (`data/publish/publicar.py`) roda depois de um `dbt build` verde e, numa **única
transação** do Postgres, apaga `serving.indicador`, `serie` e `resumo_card`, recarrega as três a
partir das `pub_*` do gold (via `COPY`), espelha `app.relatorio` em `serving.relatorio` e
registra a versão em `serving.versao`. Qualquer erro
faz rollback; os leitores enxergam a versão antiga até o commit (MVCC), então não há janela com
o portal vazio.

Proteções:

- **Só roda com testes verdes:** é um passo do mesmo job do `dbt build`; se um teste falha, o
  job para antes.
- **Série vazia é recusada:** uma landing vazia por engano apagaria o portal inteiro.
- **Checksum igual → nada a publicar:** o publisher combina o checksum da `pub_versao`
  (série, catálogo e cards) com o snapshot dos relatórios; sem mudança, não há versão nova.
- **Uma publicação por vez:** `concurrency` no workflow e lock transacional no PostgreSQL.
- **Colunas idênticas dos dois lados:** o teste `pub_colunas_iguais_ao_serving` do dbt quebra o
  build antes se o gold e o serving divergirem.

## Resultado do spike

Validado num Postgres 17 com as migrações do #60:

| Cenário | Resultado |
|---|---|
| Publicação normal | seed substituído por 466 pontos de série, 6 indicadores e 6 cards; API devolve o novo conteúdo |
| Mesmos dados de novo | "nada a publicar", nenhuma versão nova |
| Série com indicador inexistente (viola FK no meio da carga) | rollback; `serving` idêntico ao anterior, versão ruim não registrada |
| Série vazia | recusada antes de conectar; `serving` intacto |

## Consequências

- `serving.versao` guarda o histórico de publicações; `/meta/atualizacao` lê a mais recente.
- **Extensão UC08 (#35, 17/10/2026):** `serving.relatorio` passa a espelhar exatamente
  `app.relatorio`, inclusive quando vazio; o relatório de exemplo do seed pode sair na primeira
  execução. A API grava só em `app`; o publisher registra os eventos `publicou` na mesma
  transação de `serving`. Contrato e validação em
  [`../contratos/admin-relatorios-api.md`](../contratos/admin-relatorios-api.md).
- O registro em `app.execucao_pipeline` (status do run para o painel) entra com o UC11 (#33);
  o workflow já recebe o `upload_id` para isso.
