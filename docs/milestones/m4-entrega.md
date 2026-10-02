# M4 — Entrega: pipeline + API de leitura

Sprint de 30/09 a 02/10/2026 (milestone M4 do repositório, issues #2–#17). O relatório entregue
ao professor é o [`Milestone4_RelatorioImplementacao.docx`](Milestone4_RelatorioImplementacao.docx);
este documento guarda as evidências técnicas que o sustentam. O vídeo de demonstração será enviado
na tarefa até 03/10/2026.

## O que o M4 entregou

| Issue | Entrega | Responsável | PR |
|---|---|---|---|
| #2 | Postgres + Storage no Supabase, secrets e verificação automática ([m4-infra-supabase.md](m4-infra-supabase.md)) | Fernando | #52 |
| #3 | Estrutura da API: config, sessão SQLAlchemy, health check | Henrique | #59 |
| #4 | Migrações Alembic dos schemas `app` e `serving` com seed mínimo | Henrique | #60, #69 |
| #5 | Dados simulados no layout oficial da landing | Matheus | #57 |
| #6 | Projeto dbt-duckdb e camada bronze | Matheus | #53 |
| #7 | Camada silver com testes de qualidade e quarentena | Matheus | #55 |
| #8 | Camada gold: dimensões, fatos e tabelas `pub_*` | Matheus | #56 |
| #9 | Publisher gold → serving em transação única | Matheus | #67, #70 |
| #10 | Endpoints públicos de leitura | Guilherme | #64 |
| #11 | Endpoints de relatórios: lista e download | Henrique | #61 |
| #12 | Workflow `pipeline.yml` (cron 6 h + `workflow_dispatch`) | Matheus | #67 |
| #13 | Workflow `ci.yml`: lint + pytest + dbt build em PR | Guilherme | #65 |
| #14 | Spike: Delta no object storage | Matheus | #68, #71 |
| #15 | Decisão do front-end (ADR-002) | Antônio | #63 |
| #16 | Wireframes do portal público e do painel admin | Antônio | #66 |

## Evidências

### Linhagem do pipeline (`dbt docs`)

Landing → bronze → validação (`val_*`) → silver (+ quarentena) → dimensões e fatos → tabelas
`pub_*`, que têm exatamente as colunas de `serving.*`.

![Grafo de linhagem do dbt](m4/dbt-linhagem.png)

### Testes de qualidade (`dbt build`)

24 modelos, 3 seeds e 84 testes: **110 PASS, 1 WARN, 0 erros**. O aviso é intencional: o arquivo
`hospedagem_invalidas_mock.csv` traz 5 linhas inválidas (ocupação 134%, CNPJ curto, período
`13/2025`, leitos negativos, estabelecimento vazio) para exercitar a quarentena, que as barra sem
travar a publicação.

![Resultado do dbt build](m4/dbt-testes.png)

### Contrato da API (OpenAPI em `/docs`)

![Swagger da API](m4/openapi-docs.png)

### Ponta a ponta: CSV → pipeline → `serving` → `GET /api/v1/series`

Executado em 02/10 contra um Postgres 17 local (com TLS, como o publisher exige), a partir de um
banco vazio: `alembic upgrade head` → `montar_landing.py` → `dbt build` → `publicar.py` → API.
A linha `2026-08;12.241` do CSV de fluxo chega à API como `valor: 12241.0`. Em seguida, um
upload de correção (`1__fluxo_correcao_ago2026.csv`, com `12.500`) gera uma versão nova e a API
passa a devolver `12500.0`, porque o upload mais recente vence o histórico na mesma chave.
Rodar o publisher de novo sem mudança nos dados não cria versão.

![Evidência ponta a ponta](m4/ponta-a-ponta.png)

A imagem reúne as saídas reais de cada comando dessa execução, uma abaixo da outra.

### Mesmo fluxo na nuvem

- Migrações aplicadas no Supabase pelo workflow *Migrar banco* (02/10).
- Pipeline publicou no Supabase:
  [run 37019574337](https://github.com/matheusvhs/C317/actions/runs/37019574337) criou a versão
  `20261002142438-238ae2ae` (466 linhas na série), e o
  [run 37034371805](https://github.com/matheusvhs/C317/actions/runs/37034371805) terminou sem
  republicar, porque o checksum não mudou.
- Conferido pelo MCP do Supabase (somente leitura): `serving.versao` tem `seed` e
  `20261002142438-238ae2ae`, e `serving.serie` traz visitantes = 12241 em 08/2026. O checksum
  `238ae2ae` é o mesmo da execução local, ou seja, o pipeline é reproduzível fora do Actions.

### ADRs dos spikes

| ADR | Spike | Resultado |
|---|---|---|
| [ADR-002](../adr/002-front-end.md) | Escolha do front-end | Next.js (PWA) + Recharts |
| [ADR-003](../adr/003-publicacao-serving.md) | Spike 2 — publicação gold → serving | Aceito: transação única com versão e checksum |
| [ADR-004](../adr/004-delta-no-storage.md) | Spike 1 — Delta no object storage | Viável, confirmado no bucket do Supabase; adoção adiada para depois do M5 |

O spike 3 (disparo do pipeline pela API via `workflow_dispatch`) é do M6 (UC10, issue #32).

## Como reproduzir localmente

```bash
# Postgres local com TLS na porta 5432 e banco otsrs (o padrão de apps/api/config.py)
export DATABASE_URL="postgresql://postgres:postgres@localhost:5432/otsrs?sslmode=require"
(cd apps/api && .venv/bin/alembic upgrade head)
data/.venv/bin/python data/publish/montar_landing.py --destino data/landing   # sem SUPABASE_URL = só os simulados
(cd data && DBT_PROFILES_DIR=. .venv/bin/dbt build --vars '{"landing_path": "landing"}')
data/.venv/bin/python data/publish/publicar.py --duckdb data/target/observatorio.duckdb
(cd apps/api && .venv/bin/uvicorn main:app)
curl "localhost:8000/api/v1/series?indicador=visitantes&de=2026-08-01&ate=2026-08-31"
```
