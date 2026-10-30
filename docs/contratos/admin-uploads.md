# Uploads do painel — #31

A rota protegida `/admin/uploads` usa `AuthContext.buscarAdmin` e os tipos gerados do OpenAPI.
O menu e a página inicial dão acesso à tela. 401 encerra a sessão; 403 preserva a sessão
com mensagem de permissão insuficiente. Nenhuma chave de servidor é enviada ao navegador.

- GET `/api/v1/admin/uploads`: até 200 uploads mais recentes.
- POST na mesma rota: multipart com `tipo_dado` e `arquivo` CSV/XLSX.
- Resposta 201: contagens e até 200 rejeições. A tela informa quando a lista está truncada.
- Modelos em `apps/web/public/modelos/`: hospedagem, emprego, empresas e fluxo.
- POST `/api/v1/admin/uploads/{id}/publicar`: confirmação explícita; 202 apenas enfileira.
  A tela mostra a mensagem do servidor, inclusive fallback para cron, e impede novo clique
  na mesma sessão de tela. A API é a proteção definitiva contra solicitações duplicadas.

A atualização de status depende da conclusão do pipeline (#33). Não se apresenta 202 como
publicação concluída. A lista pode ser atualizada manualmente.

## Validação isolada

`TEST_PYTHON=/caminho/python node apps/web/scripts/testar-uploads.mjs` usa a API FastAPI real,
SQLite em memória, autenticação real e stubs de Storage/GitHub. Não publica no ambiente real.
As evidências em `docs/evidencias/admin-31/resultado-integracao.json` registram o escopo.
