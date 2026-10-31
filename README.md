# C317 — Plataforma Web do Observatório do Turismo de Santa Rita do Sapucaí

Projeto da disciplina **C317 (Projeto Orientado)** do Inatel, desenvolvido pelo programa
Working Life Connected em parceria com a **Secretaria Municipal de Cultura, Esporte, Lazer e
Turismo (SMCELT)** da Prefeitura de Santa Rita do Sapucaí — Edital HEIComp 2026.2.

## O problema

O Observatório do Turismo de SRS coleta dados turísticos e econômicos (hospedagem, leitos,
empresas, empregos, fluxo de visitantes) de forma manual e anual, com baixo retorno dos
estabelecimentos. O conteúdo produzido fica em arquivos internos, sem acesso público, e o
histórico se perde entre mudanças de gestão.

## O que a plataforma entrega

- Publicação organizada dos indicadores turísticos do município
- Acesso público aos relatórios e pesquisas do Observatório
- Dashboard visual com filtros por período e setor
- Painel administrativo para a SMCELT atualizar e publicar novos dados
- *(fase 2)* Coleta autônoma pelos estabelecimentos, painel Cadastur/FNRH e Inventário Turístico

## No ar

| Serviço | URL | Hospedagem |
|---|---|---|
| Portal (front) | <https://c317.mth.eus> (alias de <https://observatorio-turismo-srs.vercel.app>) | Vercel (Hobby) — `apps/web` |
| API | <https://observatorio-turismo-api.onrender.com> · [`/docs`](https://observatorio-turismo-api.onrender.com/docs) · [`/health`](https://observatorio-turismo-api.onrender.com/health) | Render (free, Docker) — `apps/api` |

Os dois publicam sozinhos a cada merge na `main`. O workflow
[`Health check`](.github/workflows/health-check.yml) chama a API a cada 10 min para o free tier do
Render não hibernar e falha (com e-mail do GitHub) se a API, o banco ou o front saírem do ar.

<details>
<summary>Como o deploy foi configurado (refazer do zero)</summary>

**API (Render).** Em dashboard.render.com → New → Blueprint → este repositório. O
[`render.yaml`](render.yaml) cria o serviço e pede os valores secretos:

- `DATABASE_URL`: a mesma URL do pooler do Supabase usada no secret do GitHub;
- `CORS_ORIGINS`: JSON com a URL de produção do front, ex. `["https://c317.mth.eus"]`;
- `CORS_ORIGIN_REGEX` (opcional): libera os previews da Vercel, ex.
  `^https://<projeto>-[a-z0-9-]+\.vercel\.app$`;
- `SUPABASE_URL` e `SUPABASE_SERVICE_ROLE_KEY`: download dos PDFs de relatórios.
- `JWT_SECRET`: chave aleatória exclusiva do servidor para as sessões administrativas;
  configuração e primeira conta em [`docs/contratos/admin-auth.md`](docs/contratos/admin-auth.md).

**Front (Vercel).** Add New → Project → este repositório, **Root Directory** `apps/web`, e a
variável `NEXT_PUBLIC_API_URL` com a URL da API (Production e Preview). Sem ela o build falha de
propósito. Cada PR ganha um preview.

**Health check.** Em Settings → Secrets and variables → Actions → Variables, criar `API_URL` e
`FRONT_URL`. Enquanto `API_URL` não existir, o workflow é pulado.

O free tier do Render dá 750 h/mês por workspace: um serviço sempre acordado consome cerca de
744 h, então não crie um segundo serviço free na mesma conta.

</details>

## Documentação

| Documento | Conteúdo |
|---|---|
| [`SECURITY_MODEL.md`](SECURITY_MODEL.md) | Modelo de ameaças: componentes, fronteiras de confiança, ativos, controles, riscos documentados e perguntas abertas para revisões de segurança |
| [`docs/runbook.md`](docs/runbook.md) | Operação para a SMCELT: publicação, incidentes, acessos, backups, recuperação e inclusão de indicadores |
| [`docs/arquitetura.md`](docs/arquitetura.md) | Arquitetura completa: decisão do motor analítico (ADR-001), modelo de dados, contrato da API, governança/LGPD, mapa dos milestones e riscos |
| [`docs/casos-de-uso.md`](docs/casos-de-uso.md) | Atores, catálogo dos 14 casos de uso e descrição expandida de UC10 (publicar dados) e UC02 (filtrar indicadores) — item 2 do Milestone III |
| [`docs/modelo-dados.md`](docs/modelo-dados.md) | Estrutura do banco: schemas `app` (OLTP) e `serving` (espelho do gold), DDL PostgreSQL e regras de estado — item 3 do Milestone III |
| [`docs/agentes.md`](docs/agentes.md) | Como o time usa agentes de código neste repositório: `AGENTS.md`, skills versionadas, convenções e boas práticas |
| [`docs/wireframes/`](docs/wireframes/) | Wireframes do portal público e do painel admin (desktop e mobile), com o mapeamento de cada tela para casos de uso e endpoints — issue #16 |
| [`docs/diagramas/`](docs/diagramas/) | Diagramas em `.drawio` + exportações `.drawio.png`: [visão de containers](docs/diagramas/01_visao_containers.drawio.png), [fluxo de publicação](docs/diagramas/02_fluxo_publicacao.drawio.png), [camada de publicação/API](docs/diagramas/03_camada_publicacao_api.drawio.png), [casos de uso](docs/diagramas/04_casos_de_uso.drawio.png) e [modelo de dados (ER)](docs/diagramas/05_modelo_dados_er.drawio.png) |

## Stack

Pipeline de dados em **dbt + DuckDB** (medalhão bronze/silver/gold) executado no GitHub Actions,
publicando em **PostgreSQL**; API em **FastAPI**; front-end a definir. Toda a stack é
Apache/MIT — sem custo recorrente e sem impedimento de licença para a Prefeitura operar,
auditar e evoluir a plataforma.

O princípio central: **o plano analítico é o cérebro, nunca o runtime do site**. Se o pipeline
falhar, o site continua no ar servindo a última versão publicada.
