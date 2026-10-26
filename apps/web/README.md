# apps/web — front-end do Observatório do Turismo SRS

Next.js (App Router) + TypeScript + Tailwind CSS v4, configurado como PWA. Decisão e alternativas
no [ADR-002](../../docs/adr/002-front-end.md). O front só conversa com a API FastAPI
(`apps/api/`); o contrato é o OpenAPI, e nenhuma tela conhece um indicador específico.

## Como rodar

Requer Node.js 20.9 ou superior.

```bash
cd apps/web
cp .env.example .env.local     # ajuste NEXT_PUBLIC_API_URL se a API não estiver em localhost:8000
npm install
npm run dev                    # http://localhost:3000
```

A API deve estar no ar para as telas que consomem dados (`uvicorn` em `apps/api`). O CORS da API
já libera `http://localhost:3000`.

| Comando | O que faz |
|---|---|
| `npm run dev` | servidor de desenvolvimento (o service worker fica desligado) |
| `npm run build` | build de produção |
| `npm run start` | serve o build de produção em `http://localhost:3000` |
| `npm run typecheck` | checagem de tipos (`tsc --noEmit`) |
| `npm run api:gerar` | regenera o contrato e os tipos da API (ver abaixo) |

## Contrato com a API

O OpenAPI da API é a fonte da verdade entre front e back. Ele fica versionado em
`apps/api/openapi.json`, e os tipos do front em `lib/api-schema.d.ts` são gerados a partir dele
com [openapi-typescript](https://openapi-ts.dev). `useApi("/series", { indicador })` deduz pela
rota o tipo da resposta e dos parâmetros, então rota, filtro ou campo inexistente quebra o
`typecheck` em vez de quebrar a tela.

Quando um schema ou endpoint da API mudar:

```bash
npm run api:gerar     # = api:contrato (exporta o OpenAPI com a .venv de apps/api) + api:tipos
npm run typecheck     # aponta as telas que precisam acompanhar a mudança
```

Commite `apps/api/openapi.json` e `lib/api-schema.d.ts` junto com a mudança. O CI falha se
algum dos dois estiver desatualizado. Não edite `lib/api-schema.d.ts` à mão. Para dar nome
curto a um modelo, use `lib/types.ts`.

A URL base vem de `NEXT_PUBLIC_API_URL` (padrão `http://localhost:8000`). Ela é fixada no build:
na Vercel, mudar a variável exige um novo deploy.

## Estrutura

```
app/                  rotas (App Router)
  layout.tsx          layout base: cabeçalho, rodapé, navegação, registro do service worker
  manifest.ts         manifest do PWA
  page.tsx            Painel (UC01 — issue #20)
  series/ relatorios/ metodologia/ sobre/ offline/
components/           Header, Footer, NavLinks (top e bottom nav), PageHeading, ExportarDados
components/GraficoSerie.tsx  gráfico + tabela de uma série e rodapé de fonte/atualização (painel e séries)
components/series/    consulta de séries com filtros na URL (UC02 — issue #21)
lib/api.ts            cliente da API tipado pelo contrato (NEXT_PUBLIC_API_URL + /api/v1)
lib/api-schema.d.ts   tipos gerados de apps/api/openapi.json (npm run api:tipos)
lib/types.ts          nomes curtos dos modelos do contrato (Indicador, PontoSerie…)
lib/useApi.ts         hook de consulta com estados carregando/erro/ok
lib/nav.ts            itens de navegação
lib/exportar.ts       geração dos arquivos CSV/JSON de um gráfico (UC03)
public/sw.js          service worker
public/icons/         ícones do PWA (192, 512, maskable e apple-touch)
```

## Identidade visual

Tokens em `app/globals.css` (bloco `@theme`), vindos do design system dos wireframes
(`docs/wireframes/`). O gradiente do projeto é `#0A4AAD → #6C5CE0 → #C750D6`: use a classe
`bg-brand-gradient` (fundos) ou `text-brand-gradient` (texto). Classes de cor do Tailwind seguem
os nomes dos tokens (`bg-surface`, `text-on-surface-variant`, `text-primary`, `border-outline-variant`…).

## PWA

- **Manifest:** `app/manifest.ts` (nome, cores, ícones, `display: standalone`).
- **Service worker:** `public/sw.js`. Páginas usam rede primeiro e caem em `/offline` sem conexão;
  estáticos (`/_next/static`, `/icons`) usam cache primeiro. Requisições à API (outra origem) nunca
  são interceptadas, para os gráficos mostrarem sempre a última publicação.
- **Nova versão do cache:** incremente `CACHE_VERSION` em `public/sw.js`.
- **Como testar:** `npm run build && npm run start`, abra `http://localhost:3000`, DevTools →
  Application → Manifest / Service Workers. Em produção o registro só acontece sobre HTTPS
  (localhost conta como seguro).



