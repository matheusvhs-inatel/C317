# AGENTS.md — contexto do projeto para agentes

Plataforma Web do **Observatório do Turismo de Santa Rita do Sapucaí**, disciplina **C317
(Projeto Orientado)** do Inatel, em parceria com a **SMCELT** da Prefeitura — Edital HEIComp
2026.2. Equipe de 4–5 alunos, 8 milestones quinzenais seguindo o SDLC.

## O princípio que decide as dúvidas de arquitetura

> **O plano analítico é o cérebro, nunca o runtime do site.**

O pipeline processa, versiona e publica; a aplicação lê de um espelho barato e rápido. Se o
pipeline cair, o site continua no ar servindo a última versão publicada. Qualquer proposta que
coloque o motor analítico no caminho de uma requisição do usuário está errada — não importa o
quanto simplifique o código.

## Stack

| Camada | Escolha | Observação |
|---|---|---|
| Front-end | Next.js (PWA) + Recharts, hospedado na Vercel | `apps/web/` · decisão no ADR-002 (`docs/adr/002-front-end.md`); front genérico por indicador, consome só a API |
| API | FastAPI + Pydantic + SQLAlchemy | `apps/api/` · OpenAPI é o contrato entre as duplas de front e back |
| Banco | PostgreSQL | schema `app` (OLTP) + schema `serving` (espelho de leitura) |
| Pipeline | dbt + DuckDB, tabelas Delta | roda no GitHub Actions (cron + `workflow_dispatch`), nunca em servidor próprio |
| Storage | Supabase Storage / Cloudflare R2 | PDFs, landing de uploads, tabelas Delta |

Toda a stack é Apache/MIT: a Prefeitura precisa poder operar, auditar e evoluir a plataforma sem
custo recorrente nem impedimento de licença. **Databricks foi avaliado e descartado** — a licença
não-comercial não sustenta uma plataforma que a SMCELT opera continuamente (o porquê completo está
no ADR-001, em `docs/arquitetura.md` §1; não reabrir essa decisão sem ler).

## Documentos que valem ler antes de propor mudança

| Documento | Quando consultar |
|---|---|
| `docs/arquitetura.md` | Sempre que a mudança tocar motor analítico, serving, contrato da API ou governança |
| `docs/casos-de-uso.md` | Antes de alterar escopo de funcionalidade — o escopo é deliberadamente pequeno |
| `docs/modelo-dados.md` | Antes de mexer em tabela, coluna ou migração |
| `docs/agentes.md` | Como o time usa agentes de código neste repositório |

## Convenções

- **Idioma**: documentação, commits e comentários em **PT-BR**; identificadores de código,
  tabelas e colunas em **inglês/snake_case** (`upload`, `execucao_pipeline` seguem o domínio em
  PT-BR já fixado no modelo de dados — mantenha o que existe, não renomeie).
- **Commits**: mensagem no imperativo com prefixo (`docs:`, `feat:`, `fix:`, `chore:`) e um corpo
  que explica o *porquê*, não o *o quê* — o diff já mostra o quê.
- **Branches**: `docs/...`, `feat/...`, `fix/...`. Nunca commitar direto na `main`.
- **PRs**: ao abrir um PR, copie as labels da issue correspondente, marque o assignee,
  defina a milestone do sprint e referencie a issue no corpo (`Ref #N`, ou `Closes #N`
  quando o PR entrega a issue inteira). Adicione o PR ao project "Observatório do Turismo
  SRS — Sprints" (`gh project item-add 3 --owner matheusvhs`) e mova a issue para
  `👀 Em revisão`. As tasks vivem no GitHub Projects; o Linear não é mais usado.
- **Schemas nunca se misturam**: `serving.*` é sempre reconstruível a partir do pipeline; `app.*`
  é a fonte da verdade transacional. Não criar FK entre os dois.
- **Estrutura congelada após o M3**: o professor proíbe mudança brusca de estrutura depois da
  especificação entregue. Indicador novo é uma linha em `serving.indicador` + o cálculo no gold —
  **sem tocar em back-end nem front-end**. Se uma proposta exige alterar API e front, provavelmente
  há um caminho pela camada de publicação.
- **LGPD**: nenhum dado pessoal entra no plano analítico. Dados de FNRH/hóspedes não são ingeridos.

## Comandos

```bash
bash docs/setup-check.sh                      # confere o ambiente de quem for desenvolver
cd apps/api && .venv/bin/uvicorn main:app --reload   # API local em http://127.0.0.1:8000/docs
cd data && DBT_PROFILES_DIR=. .venv/bin/dbt build --vars '{landing_path: fixtures/landing}'   # pipeline com dados de exemplo (Python ≤ 3.13; ver data/README.md)
python3 docs/diagramas/gerar_diagramas.py     # regenera o .drawio de casos de uso + ER
```

## Ao trabalhar neste repositório

- Diagramas: usar a skill `.agents/skills/diagramas-c317/` (identidade visual + exportação
  `.drawio.png` com `-e`).