---
name: Observatório do Turismo de Santa Rita do Sapucaí
description: Anuário estatístico municipal digital, com leitura clara e rastreabilidade dos dados.
colors:
  institutional-navy: "#24213f"
  primary: "#0a4aad"
  chart-blue: "#6c5ce0"
  chart-fill: "#5fe6e0"
  brand-blue: "#0a4aad"
  brand-violet: "#6c5ce0"
  brand-magenta: "#c750d6"
  chart-sky: "#27b7fd"
  chart-lilac: "#b986ed"
  chart-pink: "#f3b8f7"
  chart-yellow: "#fada77"
  surface: "#f9f9fc"
  surface-low: "#f0edfc"
  surface-container: "#e7e2f8"
  white: "#fff"
  on-surface: "#1e1d32"
  on-surface-variant: "#5c5b78"
  outline: "#79768e"
  outline-variant: "#dedbea"
  divider: "#e9e6f0"
  action-border: "#c7bfe4"
  focus: "#6c5ce0"
  notice-bg: "#fffaf0"
  notice-border: "#e4d8b8"
  notice-text: "#67532a"
  error: "#a92c30"
  error-container: "#fce9e8"
typography:
  headline:
    fontFamily: "Inter Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(1.6875rem, 2.6vw, 2.125rem)"
    fontWeight: 650
    lineHeight: 1.25
    letterSpacing: "-.035em"
  title:
    fontFamily: "Inter Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.1875rem"
    fontWeight: 650
    letterSpacing: "-.02em"
  body:
    fontFamily: "Inter Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.875rem"
    lineHeight: 1.7
  label:
    fontFamily: "Inter Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
  indicator:
    fontFamily: "Inter Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2rem"
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: "-.04em"
rounded:
  action: "5px"
  notice: "6px"
  panel: "8px"
  state: "12px"
spacing:
  compact: "8px"
  field-gap: "16px"
  panel: "24px"
  section: "28px"
  page: "32px"
components:
  button-export:
    backgroundColor: "{colors.white}"
    textColor: "{colors.primary}"
    rounded: "{rounded.action}"
    padding: "0 12px"
  button-retry:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.white}"
    rounded: "{rounded.panel}"
    padding: "0 16px"
  input-select:
    backgroundColor: "{colors.white}"
    textColor: "{colors.on-surface}"
    rounded: "{rounded.action}"
    padding: "0 12px"
  panel:
    backgroundColor: "{colors.white}"
    rounded: "{rounded.panel}"
    padding: "24px"
---
# Design System: Observatório do Turismo de Santa Rita do Sapucaí

## Overview

**Creative North Star: "Anuário estatístico municipal digital"**

O anuário estatístico municipal digital organiza informação pública com superfícies claras e hierarquia explícita. O gradiente azul, roxo e magenta estrutura a identidade; a paleta de apoio destaca os dados.

A autoridade vem da legibilidade, da fonte e da data, sem brasão, selo oficial ou alegação de homologação inventados. A apresentação mantém o nome do Observatório e a parceria acadêmica Inatel/SMCELT; dados simulados continuam identificados.

**Key Characteristics:**

- Hierarquia editorial com navegação explícita.
- Indicadores agrupados e números tabulares.
- Superfícies claras, bordas discretas e profundidade contida.
- Fontes, atualização e dados simulados visíveis.

## Colors

A identidade usa o gradiente diagonal `#0A4AAD → #6C5CE0 → #C750D6` nos destaques. A paleta de apoio é `#5FE6E0`, `#6C5CE0`, `#27B7FD`, `#B986ED`, `#F3B8F7` e `#FADA77`. O restante da interface mantém fundo claro e textos escuros.

### Primary

- **Gradiente institucional:** barra superior, símbolo e ações primárias. Uma camada escura preserva o contraste dos rótulos brancos.
- **Azul de ação:** links e navegação selecionada.
- **Cores de apoio:** roxo nas barras e linhas; ciano translúcido na área. Ciano, roxo e lilás destacam os indicadores.

### Neutral

- **Superfície clara:** fundo da página; branco nos painéis e controles.
- **Tinta e texto secundário:** hierarquia entre títulos, explicações, fontes e datas.
- **Contorno e divisória:** campos, agrupamentos e separação de conteúdo.

O aviso usa papel amarelo claro e tinta ocre; erros têm tokens próprios. Essas cores indicam contexto, sem atribuir automaticamente juízo positivo ou negativo à variação dos indicadores.

## Typography

**Display Font / Body Font:** Inter Variable, com fallback do sistema definido no frontmatter. Não há família monoespaçada separada.

### Hierarchy

- **Headline:** título principal fluido, peso 650, compacto e com tracking negativo.
- **Title:** títulos de painéis; no celular passam a 1.125rem.
- **Body:** descrição de página com entrelinha ampla; textos da página Sobre usam 0.9375rem, entrelinha 1.9 e largura máxima de 70ch.
- **Label:** fontes, datas e rótulos compactos; nomes de indicadores usam 0.8125rem no desktop.
- **Indicator:** valores de destaque com `font-variant-numeric: tabular-nums`; no celular passam a 1.75rem.

O piso observado é 0.75rem. Campos usam 0.8125rem no desktop e 1rem quando o ponteiro é coarse, preservando leitura e interação por toque. Não há tamanho raiz fixado: manter unidades rem para acompanhar as preferências do navegador.

## Layout

Contêiner central de até 1200px, com largura calculada subtraindo 64px da viewport; até 767px, subtrai 32px. O conteúdo começa com 32px de respiro, reduzido a 24px no celular. Painéis usam 24px internos, ou 20px por 16px no celular.

Indicadores formam uma grade única com três colunas e divisórias de 1px. No celular, usam colunas automáticas com mínimo de 10rem limitado à largura disponível; até 359px, uma coluna. Filtros têm três colunas no desktop e uma no celular. A página Sobre tem texto e coluna auxiliar; até 1000px a coluna diminui e até 767px empilha.

A navegação desktop usa uma linha horizontal; no celular torna-se barra inferior fixa de quatro destinos, com área segura e espaço correspondente no rodapé. Manter rolagem e foco livres da barra. Gráficos têm 310px de altura no desktop e 280px no celular. Na impressão, ocultar navegação, exportação e rodapé; manter painéis e indicadores juntos quando possível.

## Elevation & Depth

O sistema é predominantemente plano. Fundos, bordas e divisórias separam conteúdo sem sombras em cada painel. A exceção observada é o tooltip do gráfico, com sombra `0 4px 16px #24213f12`, para distingui-lo da série sob o ponteiro. Os gráficos não animam a entrada; o carregamento tem pulsação, desativada por preferência de movimento reduzido.

## Shapes

Cantos discretos: ações e campos usam o raio action; avisos e tooltip usam notice; painéis e agrupamentos usam panel. Estados de carregamento/erro/vazio preservam os cantos de 12px dos componentes existentes. Contornos finos e divisórias retas sustentam a composição, com ícones Lucide de traço leve.

## Components

### Buttons

Ações de exportação e download são brancas, contornadas e azuis, com rótulo explícito e ícone. Exportação tem altura mínima de 40px no desktop e 44px no celular; download e recuperação de erro têm mínimo de 44px. Recuperação e acesso administrativo usam o gradiente institucional. Hover de ações contornadas usa superfície clara somente em ponteiro fino com hover. O foco global usa contorno de 3px e afastamento de 4px.

### Cards / Containers

Painéis brancos e contornados não flutuam. Os indicadores compartilham um único contorno e divisórias; cada célula apresenta nome, período, valor, unidade, comparação e acesso à série. Manter o texto da comparação no celular e permitir quebra de linha.

### Inputs / Fields

Campos com rótulo acima, contorno visível, fundo branco e altura mínima de 44px. Estado desabilitado usa opacidade de 0.6 e cursor apropriado. Preservar controles nativos e nomes acessíveis.

### Navigation

Links desktop incluem ícone e nome explícito, com altura mínima de 52px; a seleção usa sublinhado estrutural de 3px e peso 650. No celular, cada destino tem ícone, texto, altura mínima de 62px e seleção por fundo tonal e borda superior. `aria-current="page"` identifica a página ativa.

### Gráficos, fontes e tabela

Séries anuais usam barras; demais séries usam área linear. A legenda identifica série e contagem de períodos. Eixos são discretos e valores formatados no padrão local. A tabela alternativa é expansível, com resumo acessível, cabeçalhos e números alinhados à direita. Fonte e última atualização encerram a leitura. Carregamento, vazio, erro e nova tentativa continuam componentes próprios.

## Marcas institucionais

As marcas fornecidas na pasta local `logo temp/` viraram derivados em `apps/web/public/brand/`: `observatorio.png` (de `Observatório do Turismo/Logo_OT_preto.png`, usado no cabeçalho como link para a página inicial), `prefeitura.png` (de `Logos em PNG/Prancheta 6.png`), `smcelt.png` (de `SMCELT/Logo_SMCELT_principal_semfundo.png`), `comtur.png` (de `COMTUR/Logo_COMTUR_2025_principal.png`), `circuito-mantiqueira.png` (de `CTCM/Circuito.png`) e `minas-gerais.png` (de `Minas Gerais/marcaminas.png`), estes cinco na faixa “APOIO:” do rodapé, acima do bloco navy.

Os derivados apenas apararam as margens transparentes e reduziram para resolução prática de retina, sem deformar, recortar o desenho ou alterar cores; a cópia da Prefeitura removeu ainda um artefato de exportação isolado, distante da marca. Os originais permanecem intactos. A faixa institucional só identifica as marcas enviadas, sem links nem alegação de patrocínio ou homologação; não existe logo do Inatel no pacote.

## Do's and Don'ts

### Do:

- Do preservar fonte, data e aviso de dados simulados junto à leitura analítica.
- Do usar números tabulares em indicadores e tabelas.
- Do manter a comparação “ante período anterior” legível também no celular.
- Do preservar foco visível, rótulos, estados e tabela alternativa aos gráficos.

### Don't:

- Don't inventar brasão, selo de órgão público ou homologação.
- Don't transformar dados de demonstração em aparência de publicação oficial.
- Don't reduzir texto abaixo do piso observado de 0.75rem.
- Don't substituir o catálogo dinâmico por indicadores fixos na interface.
