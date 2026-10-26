# Portal institucional

Redesenho do Observatório do Turismo com a stack existente: Next.js, React, Tailwind, Recharts e Lucide. A direção visual usa azul-marinho, superfícies claras, indicadores com números tabulares e hierarquia de publicação estatística. Não representa homologação ou identidade oficial de governo.

O cabeçalho, a navegação, os indicadores, os gráficos, as séries, os relatórios e a metodologia seguem a mesma linguagem. Fontes, períodos e o aviso de dados simulados ficam explícitos; cada indicador leva à sua série. A página Sobre descreve o contexto acadêmico real do projeto.

## Evidências

- [Painel desktop](desktop-painel.png)
- [Painel mobile](mobile-painel.png)
- [Texto ampliado em 200%](mobile-texto-200.png)
- [Resultado automatizado completo](resultado.json)

Build de produção e TypeScript aprovados. Auditoria em Chrome headless de seis rotas, em 1440, 768, 390 e 320 pixels: sem violações axe A/AA ou overflow horizontal. Lighthouse: 100 em acessibilidade, boas práticas e SEO, sem auditorias reprovadas nessas categorias. Os testes verificam teclado, campos touch, filtros na URL, tabela, download JSON, gráfico anual, estados vazio/erro e fallback offline.

As capturas usam uma API local com dados fictícios, sem credenciais ou alterações nos dados publicados. A ampliação de texto mede a fonte antes/depois (13 → 26 px). Não houve teste em dispositivo físico; os resultados automatizados não constituem certificação integral de acessibilidade.

Para reproduzir, instale as dependências existentes com `npm ci --prefix apps/web` e execute:

```sh
NEXT_PUBLIC_API_URL=http://127.0.0.1:8031 npm run build --prefix apps/web
QA_OUTPUT=/private/tmp/c317-institucional-qa node apps/web/scripts/auditar-portal.mjs
```

O auditor inicia e encerra a API fictícia e o servidor local. Requer Chrome; `CHROME_PATH` permite indicar seu executável.
