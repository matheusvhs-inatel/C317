# Revisão do portal — issue #26

Verificação em 16/10/2026 sobre a main com as PRs #79–#81 integradas e as correções desta
branch. Build de produção, Chrome headless, API local com dados explicitamente fictícios.
Nenhuma credencial ou dado do banco da equipe foi utilizado.

## Correções

- O link de salto apenas rolava: `main` agora recebe foco com `tabIndex={-1}`. O teste usa
  Tab e Enter e confere `document.activeElement`.
- Branco sobre magenta tinha contraste 3,79:1. O gradiente mantém suas cores com uma camada
  escura; o mínimo em 101 posições é **6,31:1**. A navegação superior usa superfícies opacas.
  O axe não verifica o fundo em gradiente, por isso há também uma checagem numérica.
- Bordas dos campos usam `outline`, com contraste de 4,47:1 sobre branco.
- Campos em dispositivos de toque usam pelo menos 16 px, mantendo o zoom do usuário.
  Área segura e margens de rolagem preservam o conteúdo e o foco acima da barra inferior.
  Textos extensos podem quebrar dentro do conteúdo.
- Skeletons ficam estáticos com preferência por movimento reduzido. O gráfico mostra os
  valores diretamente, sem interpolação na carga ou na troca de indicador.

## Resultado

| Verificação | Resultado |
|---|---|
| TypeScript e build | passaram |
| axe WCAG A/AA: seis páginas × quatro larguras | nenhuma violação detectada |
| Larguras 320, 390, 768 e 1440 px | sem overflow horizontal |
| Texto a 200% no mobile | sem overflow horizontal |
| Salto, foco acima da barra e exportação CSV com Enter | passaram |
| Gráfico com tabela semântica dos mesmos pontos | visível e operável |
| Estados vazio e erro | sem violações detectadas |
| Lighthouse: acessibilidade / boas práticas / SEO | 100 / 100 / 100 |
| Manifesto com ícones e fallback sem rede | passaram |

O Lighthouse instalado não oferece mais a categoria PWA; manifesto e fallback offline foram
testados diretamente no navegador. O resultado não é uma certificação WCAG. Leitor de tela,
aparelho físico, Safari, teclado virtual e instalação no celular permanecem sem validação.
As notas são da página inicial local, não do deploy. `/series` usa a implementação da #79.
Download real de PDF/Storage não faz parte desta auditoria.

## Evidências

- [Resultado](resultado.json), [Lighthouse completo](lighthouse.html), [print](lighthouse-resumo.png).
- [Painel desktop](desktop-painel.png), [painel mobile](mobile-painel.png),
  [relatórios desktop](desktop-relatorios.png), [relatórios mobile](mobile-relatorios.png).
- [Tabela e teclado](teclado-tabela.png), [texto a 200%](mobile-texto-200.png),
  [vazio](mobile-vazio.png), [erro](mobile-erro.png), [offline](pwa-offline.png).

## Reproduzir

Na raiz, com Node e Chrome instalados:

```bash
npm ci --prefix apps/web
npm ci --prefix apps/web/scripts
npm run typecheck --prefix apps/web
NEXT_PUBLIC_API_URL=http://127.0.0.1:8031 npm run build --prefix apps/web
npm run audit:portal --prefix apps/web
```

O script inicia e encerra seus servidores nas portas 8031 e 3017; elas e a porta 9227 do
Chrome precisam estar livres. No macOS usa o Chrome em `/Applications`; em outro sistema,
informe `CHROME_PATH`. `QA_OUTPUT` permite salvar a rodada fora desta pasta. O comando sai
com erro se houver violação axe, overflow, falha de foco ou outro teste reprovado.
