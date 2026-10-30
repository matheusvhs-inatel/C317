# Autenticação do painel — UC06 / #28

A API autentica contas individuais de `app.usuario`, com hash Argon2id em `senha_hash`.
A conta existe desde a migração 0001. A #103 acrescenta contadores efêmeros em app.login_limits; não há acesso ao plano analítico.
As consultas públicas continuam anônimas.

## Configuração e primeira conta

1. Instale `apps/api/requirements.txt` e aplique as migrações existentes (`alembic upgrade head`).
2. Gere uma chave aleatória com `python -c "import secrets; print(secrets.token_hex(32))"`.
   Configure `JWT_SECRET` no `.env` local ou no ambiente da API no Render. A chave é exclusiva
   do servidor, tem pelo menos 32 bytes e não deve aparecer em código, logs ou variáveis
   `NEXT_PUBLIC_*`. `JWT_EXPIRE_MINUTES` aceita 1 a 120 e vale 30 por padrão.
3. Dentro de `apps/api`, com o ambiente virtual ativo, execute:

   ```bash
   python scripts/criar_usuario.py --nome "Nome do gestor" --email gestor@example.org --papel admin
   ```

   A senha é solicitada duas vezes com `getpass`, sem eco, e deve ter entre 12 e 1024
   caracteres. Não é passada por argumento nem gravada em texto puro. O comando também cria
   editores (`--papel editor`, padrão) e rejeita e-mails duplicados sem alterar a conta existente.
   Use `DATABASE_URL` da instância pretendida; o comando não cria nem migra tabelas.

Sem `JWT_SECRET`, login e validação de tokens retornam 503; o portal público e `/health`
continuam disponíveis. Uma chave preenchida com menos de 32 bytes é erro de configuração.

## Contrato para #29 (login e sessão do front)

`POST /api/v1/admin/login`, JSON:

```json
{"email": "gestor@example.org", "senha": "<senha informada pela pessoa>"}
```

O e-mail é normalizado para minúsculas, sem espaços nas pontas. A senha é preservada exatamente.
Sucesso 200:

```json
{"access_token": "<JWT>", "token_type": "bearer", "expires_in": 1800}
```

O JWT usa HS256 com algoritmo fixo, `sub` igual ao ID do usuário, `iat`, `exp`, emissor
`c317-api` e destinatário `c317-admin`. Não contém nome, e-mail, senha ou hash.
As respostas de login e sessão têm `Cache-Control: no-store`.

- 401: e-mail ou senha incorretos, conta inexistente ou inativa; a mensagem é a mesma.
- 429: excesso de tentativas, mensagem genérica e `Retry-After` em segundos.
- 422: corpo inválido.
- 503: autenticação sem chave configurada.

`GET /api/v1/admin/me`, com `Authorization: Bearer <JWT>`, retorna 200 com
`{id, nome, email, papel}`. Não retorna hash ou senha. Sem token, com token inválido/expirado
ou usuário excluído/inativo, retorna 401 e `WWW-Authenticate: Bearer`.

O front deve manter a sessão em memória, usar `expires_in` para a expiração e limpar o token
no logout ou ao receber 401. Recarregar a página exige novo login. Não há refresh token nem
endpoint de logout no escopo da #28: sair no navegador não revoga uma cópia já emitida do JWT.
Desativar a conta em `app.usuario.ativo` bloqueia imediatamente seus tokens; trocar a chave
invalida todas as sessões. Produção exige HTTPS.

## Autorização e integração de novas rotas

Todas as rotas administrativas autenticadas devem ser registradas no router
`apps/api/routers/admin.py`, que aplica `Depends(exigir_editor)` ao conjunto. O login é
registrado separadamente e é a única exceção anônima. Para organizar futuras funcionalidades:

```python
# Em routers/admin.py, usando os routers de uploads/relatórios quando forem implementados:
router.include_router(uploads.router, prefix="/uploads")
router.include_router(relatorios_admin.router, prefix="/relatorios")
```

`dependencies.exigir_editor` aceita `admin` e `editor`. Para uma ação exclusiva de administrador,
adicione `Depends(exigir_admin)` à rota. Ambos devolvem o `Usuario` para registrar autoria;
papel insuficiente retorna 403. O papel e o estado ativo são consultados no banco a cada
requisição: permissões alteradas não dependem da expiração do token.

O OpenAPI versionado documenta `SessaoAdmin` como HTTP Bearer. A geração dos tipos do front
acompanha esse contrato. Os testes conferem que todas as operações `/api/v1/admin/*`, exceto
login, declaram essa proteção e que as operações públicas permanecem sem exigência de sessão.

Validação automatizada usa SQLite isolado para os contratos HTTP, senha, criação de usuário,
assinatura/expiração do JWT, desativação e papéis. Não cria contas no banco compartilhado.

## Limites de login (#103)

Janela fixa de 15 minutos, 30 tentativas por origem e 10 por conta; os parâmetros são
LOGIN_WINDOW_SECONDS, LOGIN_ORIGIN_LIMIT e LOGIN_ACCOUNT_LIMIT. Contadores compartilhados
no PostgreSQL, sem bloqueio permanente ou extensão da janela por tentativas bloqueadas.
Migração obrigatória antes do deploy. Sem conexão ao contador, login retorna 503.
Política de proxies, evidências e limitações em [seguranca-103.md](../seguranca-103.md).
403 mantém a sessão; 401 encerra. Memória não elimina o risco de XSS.
