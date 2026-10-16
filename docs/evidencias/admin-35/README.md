# Validação da interface administrativa — #35

Executada em 16/10/2026 com Chrome headless. O componente foi montado em uma rota temporária
somente para o teste, com adaptador Bearer e API interceptada pelo Playwright. Essa rota,
o token fictício e a API de teste não fazem parte da entrega.

- Envio multipart e Authorization Bearer conferidos.
- Sucesso e HTTP 401 testados; o arquivo permanece selecionado quando o envio falha.
- Desktop (1440 px) e mobile (390 px) sem overflow horizontal.
- axe WCAG A/AA no componente: nenhuma violação detectada.
- TypeScript e build de produção verificados sem a rota temporária.

Também conferidos: metadados do PDF e remoção de temas repetidos antes de serializar o multipart. O aviso de sucesso informa recebimento, sem afirmar publicação concluída.

Evidências: [resultado](resultado.json), [mobile](mobile-sucesso.png),
[desktop](desktop-sucesso.png) e [erro de sessão](erro-sessao.png).

Para repetir os cenários após a integração, entre no painel de desenvolvimento com uma conta
de teste, execute os envios contra a API de testes e simule a expiração da sessão. Nunca
use chaves privilegiadas no navegador. Backend real, layout autenticado e publicação ponta
a ponta continuam dependências; os screenshots não comprovam esses fluxos em produção.
