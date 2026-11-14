# Plano analítico — dbt + DuckDB

Projeto dbt que transforma as planilhas da SMCELT em indicadores publicáveis, na arquitetura
medalhão (`docs/arquitetura.md` §5). Roda no GitHub Actions, nunca no caminho de uma requisição
do site.

```
landing/<tipo>/*.csv  →  bronze  →  silver  →  gold (pub_*)  →  publisher  →  Postgres serving.*
```

## Ambiente

O dbt ainda não suporta Python 3.14 — use 3.12 ou 3.13.

```bash
cd data
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
export DBT_PROFILES_DIR=.          # o profiles.yml fica no próprio projeto (sem segredos)
```

## Rodando

```bash
.venv/bin/dbt build                                         # usa data/landing/ (vazio em dev)
.venv/bin/dbt build --vars '{landing_path: fixtures/landing}'   # fixtures mínimos (testes/CI)
.venv/bin/dbt build --vars '{landing_path: mock/landing}'       # série simulada completa (demo)
.venv/bin/dbt docs generate && .venv/bin/dbt docs serve     # grafo de linhagem
```

O banco DuckDB é gerado em `target/observatorio.duckdb` (fora do git) e pode ser recriado a
qualquer momento — a fonte da verdade são os arquivos da landing.

## Publicação (pipeline completo)

O workflow `.github/workflows/pipeline.yml` roda a cada 6 horas e sob demanda (*Actions →
Pipeline de dados → Run workflow*):

1. `publish/montar_landing.py` — monta `landing/` com os dados simulados (`mock/landing`) e os
   uploads do bucket (`landing/<tipo>/`); sem `SUPABASE_URL`, usa só os simulados.
2. `dbt build` — se algum teste falhar, para aqui e nada é publicado.
   `publish/execucoes.py` marca o run em `app.execucao_pipeline` (iniciar/finalizar; UC11).
3. `publish/publicar.py` — copia as `pub_*` para `serving.*` numa única transação (ADR-003);
   recusa série vazia e não republica se o checksum não mudou.
4. A quarentena (`target/quarentena.csv`) e o `run_results.json` ficam anexados ao run.

Localmente, com um Postgres que já tenha as migrações da API aplicadas:

```bash
python3 publish/montar_landing.py --destino landing
DBT_PROFILES_DIR=. .venv/bin/dbt build --vars '{landing_path: landing}'
DATABASE_URL=postgresql://... .venv/bin/python publish/publicar.py --duckdb target/observatorio.duckdb
```

## Landing

Uma subpasta por tipo de dado, com os mesmos nomes de `app.upload.tipo_dado`:

```
landing/
  hospedagem/   emprego/   empresas/   fluxo/
```

- Em dev, `data/landing/` fica fora do git. Para ter dado, use os mocks (`mock/landing`, abaixo).
- No pipeline, é a cópia local da landing do object storage.
- **Convenção de nome:** a API grava cada upload como `<upload_id>__<nome-original>.csv`. O
  prefixo vira `_upload_id` no bronze; sem prefixo (mock ou dado histórico), fica NULL.
- **Encoding:** UTF-8 por padrão. Para testar uma exportação do Excel em latin-1:
  `--vars '{csv_encoding: latin-1}'`. Todos os arquivos de uma execução precisam ter o mesmo
  encoding — por isso o upload (M6) deve normalizar para UTF-8 antes de gravar na landing.

### Layout de cada tipo

O silver espera estas colunas (cabeçalho em minúsculas, exatamente com estes nomes). Colunas a
mais são ignoradas; coluna faltando ou valor inválido manda a linha para a **quarentena** com o
motivo, sem quebrar o pipeline. É o formato dos dados simulados (#5) e dos modelos de
planilha do upload (M6).

| Tipo | Colunas | Chave (sem repetição) |
|---|---|---|
| `hospedagem` | `periodo`, `cnpj`, `estabelecimento`, `leitos`, `ocupacao_pct` | `periodo` + `cnpj` |
| `emprego` | `periodo`, `cnae`, `vinculos` | `periodo` + `cnae` |
| `empresas` | `periodo`, `cnae`, `empresas` | `periodo` + `cnae` |
| `fluxo` | `periodo`, `visitantes` | `periodo` |

- **periodo:** mensal (`2025-01`, `2025/1`, `01/2025`) ou anual (`2025`).
- **Números:** aceita formato brasileiro (`1.234,5`, `4.200`) ou simples (`61.5`). Contagens
  (`leitos`, `vinculos`, `empresas`, `visitantes`) precisam ser inteiras; `ocupacao_pct` vai de 0 a 100.
- **cnpj / cnae:** com ou sem pontuação. O setor turístico sai do CNAE pelo seed
  `seeds/cnae_setor.csv` (ACT do IBGE); CNAE fora da lista fica fora do turismo.
- **Repetição:** a mesma chave em mais de um arquivo fica com o upload mais recente — um upload
  novo corrige o dado histórico sem precisar apagar nada.

## Camadas

| Camada | Regra | Estado |
|---|---|---|
| **bronze** | Cópia fiel: todas as colunas como texto, nada é corrigido. Metadados `_arquivo`, `_hash` (SHA-256 dos bytes, igual a `app.upload.hash_sha256`), `_ingerido_em`, `_upload_id`. Tipo sem arquivo gera tabela vazia. | pronto |
| **silver** | Tipado, validado e deduplicado pela chave de cada tipo; setor pelo CNAE. Linha inválida vai para `silver_quarentena` com motivo legível e o registro original (JSON) — alimenta `app.upload.linhas_rejeitadas`. dbt tests barram a promoção se algo escapar. | pronto |
| **gold** | Dimensões (`dim_periodo`, `dim_setor`, `dim_estabelecimento`), fatos (`fct_*`) e a camada de publicação `pub_indicador`, `pub_serie` (formato longo), `pub_resumo_cards`, `pub_versao` — colunas idênticas às de `serving.*`, garantido pelo teste `pub_colunas_iguais_ao_serving`. `serving.relatorio` não passa por aqui: espelha `app.relatorio`, e quem copia é o publisher. | pronto |

### Indicador novo

1. Uma linha em `seeds/indicadores.csv` (id, nome, unidade, fonte, metodologia, periodicidade).
2. Um bloco `union all` em `models/gold/publicacao/pub_serie.sql` com o cálculo.

Só isso: API e front-end leem `serving.serie` genericamente e passam a mostrar o indicador.

## Dados simulados (mock)

**Não temos acesso aos dados reais do Observatório.** `mock/gerar_mock.py` gera uma série
plausível no layout oficial, em `mock/landing/`, versionada no git:

```bash
python3 mock/gerar_mock.py      # regenera; determinístico (semente fixa), sempre o mesmo resultado
```

| Tipo | Conteúdo |
|---|---|
| hospedagem | 20 meios de hospedagem fictícios, mensal jan/2019–ago/2026, ~8% de meses sem resposta |
| emprego / empresas | anual 2019–2025, 8 CNAE do turismo + 2 fora (supermercado, eletrônicos) |
| fluxo | visitantes mensais jan/2019–ago/2026 |
| inválidas | `hospedagem_invalidas_mock.csv`: 5 linhas com erro, para demonstrar a quarentena |

Modelo: tendência de ~2% ao ano, sazonalidade de Santa Rita (pico em agosto com o HackTown e em
outubro com a FETIN, vale em dezembro/janeiro), queda da pandemia em 2020 e recuperação em 2021.
Estabelecimentos têm "(fictício)" no nome e CNPJs começando com `00`.

A fonte de todos os indicadores (seed `indicadores`) diz **"Dados simulados para demonstração"**,
e ela aparece em todo gráfico do portal. Quando os dados reais chegarem, eles entram pela
landing normal — e a fonte no seed é atualizada.

## Fixtures

A validação de qualidade do gold e os cenários de rollback do publisher estão
documentados em [`docs/testes-pipeline.md`](../docs/testes-pipeline.md), com execução
local em PostgreSQL descartável e evidências do CI (#41).

`fixtures/landing/` tem poucas linhas **fictícias** (CNPJs `000…`, estabelecimentos "Exemplo") para o
CI e para testar localmente, nos quatro tipos. Algumas linhas são inválidas de propósito — o
build com fixtures termina com `WARN` na quarentena (6 linhas, uma delas um número grande demais para INTEGER), e isso é o esperado.
