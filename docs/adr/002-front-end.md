# ADR-002: Front-end — Next.js PWA, Recharts e hospedagem na Vercel

**Status:** Proposto (rascunho para validação do time)  
**Data:** 2026-10-01  
**Decisores:** equipe C317 (issue #15)  
**Relacionado:** ADR-001 (motor analítico, `docs/arquitetura.md` §1) · bloqueia #18 (setup do front)

## Contexto

A decisão do front-end foi adiada no Milestone 3 porque a arquitetura é *contract-first*: o
contrato OpenAPI do FastAPI já está congelado e é o que liga front, back e dados. O Milestone 5
(front público) começa em 05/10 e depende desta decisão.

Forças em jogo:

- A disciplina exige "Web e/ou Mobile ou PWA"; um único código com PWA atende.
- O front é **genérico por indicador**: consome `/indicadores`, `/series`, `/dashboard/resumo`,
  `/relatorios` e `/meta/atualizacao`, sem código específico para um indicador.
- Todo gráfico deve mostrar **fonte** e **última atualização**.
- Dois fronts em um só app: portal público (M5) e painel admin com login (M6).
- Equipe de graduação, prazo curto: a ferramenta precisa ser simples e conhecida pelo time.
- Princípio do projeto (ADR-001): a Prefeitura precisa poder operar a plataforma **sem custo
  recorrente nem impedimento de licença**.

## Decisão

1. **Framework:** Next.js (App Router) configurado como PWA (manifest + service worker), em
   `apps/web/`.
2. **Biblioteca de gráficos:** Recharts.
3. **Hospedagem:** Vercel (plano Hobby durante o desenvolvimento e a demo).
4. **Salvaguarda de portabilidade:** não usar recursos exclusivos da Vercel (KV, Postgres, Edge
   Config, Analytics, etc.). O front só fala com a API por uma variável de ambiente
   (`NEXT_PUBLIC_API_URL`), de modo que migrar de hospedagem seja trocar o deploy, não o código.

## Opções consideradas

### Framework

| Opção | Complexidade | Familiaridade do time | Observação |
|---|---|---|---|
| **Next.js PWA (escolhida)** | Média | Alta | Roteamento, layouts separados (portal x painel) e deploy simples |
| Vite + React (SPA) | Baixa | Média | Mais leve, mas sem roteamento/layouts prontos; PWA exige plugin |

### Biblioteca de gráficos

| Opção | Complexidade | Custo/peso | Observação |
|---|---|---|---|
| **Recharts (escolhida)** | Baixa | Leve | Declarativa, feita para React; cobre séries temporais e barras com tooltip e legenda |
| Apache ECharts | Média | Mais pesada | Mais poderosa, mas sobredimensionada para cards e séries simples |

`/series` vem em formato longo, então um único componente de gráfico serve para qualquer
indicador. No App Router, os componentes de gráfico são Client Components (`"use client"`).

### Hospedagem

| Dimensão | Vercel Hobby (escolhida) | Cloudflare Pages (export estático) |
|---|---|---|
| Facilidade com Next.js | Máxima, zero configuração | Alta, mas exige `output: 'export'` ou o adaptador OpenNext |
| Custo | $0 no Hobby | $0 |
| Familiaridade do time | Alta (já usada por membros da equipe) | Baixa |
| Licença para uso institucional | **Restrita**: Hobby é só para uso pessoal e não comercial | Sem essa restrição identificada |
| Limites do free tier | Cota mensal; ao estourar, o recurso fica indisponível por cerca de 30 dias | Builds limitados por mês; requisições estáticas ilimitadas |

Valores e termos conferidos nas páginas oficiais da Vercel e da Cloudflare em out/2026; revisar
antes do handoff, pois mudam com frequência.

## Análise de trade-offs

A Vercel ganha em **velocidade de entrega e familiaridade**: o time já conhece a plataforma, o
deploy por Git é imediato e o M5 começa em três dias. O custo dessa escolha é de **licença**: o
mesmo critério que descartou o Databricks no ADR-001 (licença não comercial incompatível com a
operação contínua pela SMCELT) aplica-se ao plano Hobby da Vercel. Para o período acadêmico
(desenvolvimento e demo final) o risco é baixo. Para a operação pela Prefeitura ele precisa de uma
decisão explícita antes do M8.

## Consequências

**Fica mais fácil**

- Setup do front (#18) e deploy contínuo por Pull Request, com preview por branch.
- Um único código para portal público, painel admin e versão mobile (PWA).
- Gráficos de qualquer indicador com o mesmo componente.

**Fica mais difícil**

- Garantir que a operação pela SMCELT esteja em plano compatível com a licença.
- Manter o front sem recursos proprietários da Vercel (disciplina do time).

**A revisitar**

- Antes do handoff (M8, #48 "Plano de evolução"): escolher entre (a) plano Pro da Vercel, com
  conta da Prefeitura, ou (b) migrar para Cloudflare Pages com export estático. A salvaguarda 4
  mantém as duas saídas abertas.
- Limites de uso do free tier, que entram no plano de evolução.

## Itens de ação

1. [ ] Time validar este ADR (Status: Proposto → Aceito)
2. [ ] Criar `apps/web/` com Next.js conforme este ADR (#18)
3. [ ] Conectar o repositório à Vercel e definir `NEXT_PUBLIC_API_URL`
4. [ ] Atualizar a tabela de stack do `CLAUDE.md` (feito neste rascunho)
5. [ ] Registrar a decisão de licença/hospedagem no plano de evolução (#48)
