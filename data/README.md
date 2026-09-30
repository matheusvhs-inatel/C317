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
.venv/bin/dbt build --vars '{landing_path: fixtures/landing}'   # com os dados de exemplo
.venv/bin/dbt docs generate && .venv/bin/dbt docs serve     # grafo de linhagem
```

O banco DuckDB é gerado em `target/observatorio.duckdb` (fora do git) e pode ser recriado a
qualquer momento — a fonte da verdade são os arquivos da landing.

## Landing

Uma subpasta por tipo de dado, com os mesmos nomes de `app.upload.tipo_dado`:

```
landing/
  hospedagem/   emprego/   empresas/   fluxo/
```

- Em dev, `data/landing/` fica fora do git. Coloque ali os CSVs digitalizados para testar.
- No pipeline, é a cópia local da landing do object storage.
- **Convenção de nome:** a API grava cada upload como `<upload_id>__<nome-original>.csv`. O
  prefixo vira `_upload_id` no bronze; sem prefixo (dado histórico digitalizado), fica NULL.
- **Encoding:** UTF-8 por padrão. Para testar uma exportação do Excel em latin-1:
  `--vars '{csv_encoding: latin-1}'`. Todos os arquivos de uma execução precisam ter o mesmo
  encoding — por isso o upload (M6) deve normalizar para UTF-8 antes de gravar na landing.

## Camadas

| Camada | Regra | Estado |
|---|---|---|
| **bronze** | Cópia fiel: todas as colunas como texto, nada é corrigido. Metadados `_arquivo`, `_hash` (SHA-256 dos bytes, igual a `app.upload.hash_sha256`), `_ingerido_em`, `_upload_id`. Tipo sem arquivo gera tabela vazia. | pronto |
| **silver** | Tipagem, deduplicação, CNAE/CNPJ, dbt tests de qualidade e quarentena | issue #7 |
| **gold** | Dimensões, fatos e `pub_*` 1:1 com `serving.*` | issue #8 |

## Fixtures

`fixtures/landing/` tem dados **fictícios** (CNPJs `000…`, estabelecimentos "Exemplo") para o
CI e para testar localmente. O layout das colunas é provisório até a digitalização dos
relatórios (issue #5) definir o layout oficial de cada tipo — o bronze não depende dele.
