# Validação do formulário administrativo de relatórios — #35

## Integração (27/10/2026) — navegador real contra a API real

Roteiro executável em `apps/web/scripts/testar-formulario-relatorios.mjs`, com a
API FastAPI de verdade servida por `apps/web/scripts/api_teste.py` (SQLite em
memória com schema `app`, usuário Argon2, JWT real e Storage substituído por stub
local). Para repetir:

```bash
# terminal 1 — API de teste (só localhost, nunca o banco/Storage da equipe)
apps/api/.venv/bin/python apps/web/scripts/api_teste.py --porta 8123 --cors http://127.0.0.1:3018
# terminal 2 — front de desenvolvimento apontando para a API de teste
cd apps/web && NEXT_PUBLIC_API_URL=http://127.0.0.1:8123 npm run dev -- --port 3018
# terminal 3 — cenários
cd apps/web && node scripts/testar-formulario-relatorios.mjs
```

O script reutiliza os servidores se já estiverem no ar e só segue depois de
conferir o fingerprint `c317-relatorios-e2e` em `GET /_teste/identidade`, para
nunca enviar credenciais ou mutações a uma API que não seja o sandbox. Resultado:
**18 verificações passaram**.

Cenários com backend real (sem mock): acesso anônimo redirecionado ao login;
login com JWT real; navegação pelo card da home e pelo link do shell
(`aria-current`); envio multipart com `Authorization` Bearer conferido no
servidor, temas `turismo, TURISMO, eventos` serializados como `["turismo","eventos"]`,
201 `{id}` e formulário limpo; duplo clique gera um único POST (resposta do
servidor atrasada para isolar a janela de `enviando`); número acima de
2147483647, título vazio ou com 251 caracteres, resumo com 5001, tema com 81 e 21
temas barram no cliente com foco no alerta — sem request — e limpam o aviso de
sucesso anterior; 409 (número/ano repetidos), 413 (limite do servidor via
`_teste/limite`) e 415 (conteúdo não-PDF) **reais** preservando campos e arquivo;
401 real (usuário desativado via `_teste/usuario`) encerra a sessão e redireciona
a `/admin/login?motivo=expirada`; 403 real (papel rebaixado) mostra permissão
insuficiente mantendo a sessão; mobile 390 px sem overflow e todos os controles
com nome acessível.

Cenários com stub de rota (único uso de mock, para falhas que o sandbox não
produz): 422 e 503 preservam o formulário e mostram a mensagem amigável.

Evidências: [resultado-integracao.json](resultado-integracao.json),
[integracao-desktop-sucesso.png](integracao-desktop-sucesso.png),
[integracao-mobile.png](integracao-mobile.png) e
[integracao-erro-sessao.png](integracao-erro-sessao.png). Nas capturas, o overlay
de desenvolvimento do Next foi ocultado só na screenshot via CSS
(`nextjs-portal{display:none}`), sem mexer na aplicação.

Escopo real: o envio até `app.relatorio` está comprovado; o publisher, o espelho
em `serving.relatorio` e a aparição no portal **não** foram exercitados por este
E2E (cobertura já existente em `tests/test_publicacao_relatorios.py` da API).

## Spike anterior (16/10/2026) — componente isolado

Executado com Chrome headless antes da integração: o componente foi montado em
rota temporária com adaptador Bearer e API interceptada pelo Playwright. Rota,
token fictício e API de teste daquele spike não fazem parte da entrega.

- Envio multipart e Authorization Bearer conferidos.
- Sucesso e HTTP 401 testados; o arquivo permanece selecionado quando o envio falha.
- Desktop (1440 px) e mobile (390 px) sem overflow horizontal.
- axe WCAG A/AA no componente: nenhuma violação detectada.

Evidências: [resultado.json](resultado.json), [desktop-sucesso.png](desktop-sucesso.png),
[mobile-sucesso.png](mobile-sucesso.png) e [erro-sessao.png](erro-sessao.png).
