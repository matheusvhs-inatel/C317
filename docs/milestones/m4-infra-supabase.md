# M4 — Infraestrutura compartilhada

Prioridade: urgente. Prazo informado: 30/09/2026.
Branch: `feat/m4-infra-supabase`.

## Checklist

- [x] Criar projeto PostgreSQL gerenciado no Supabase (ativo, plano Free, região São Paulo).
- [x] Criar bucket privado `c317` com prefixos `landing/`, `delta/`, `relatorios/` (existência e privacidade verificadas).
- [x] Cadastrar secrets no repositório `matheusvhs/C317` (nomes verificados pelo CLI).
- [x] Criar `apps/api/.env.example` e `data/.env.example`, sem credenciais reais.
- [x] Validar conexão PostgreSQL com SSL e leitura/escrita no Storage pelo GitHub Actions.
- [ ] Compartilhar acessos com os membros identificados da equipe por canal privado.

Os arquivos de exemplo documentam as variáveis; o código atual ainda não carrega
esses arquivos nem implementa a conexão com banco ou storage.

### Progresso verificado em 30/09/2026

- GitHub CLI autenticado como `Stenishh`, com permissão `WRITE` em `matheusvhs/C317`.
- Variáveis de Actions cadastradas e verificadas: `SUPABASE_STORAGE_BUCKET`,
  `STORAGE_LANDING_PREFIX`, `STORAGE_DELTA_PREFIX`, `STORAGE_REPORTS_PREFIX`.
- Secrets cadastrados e validados pelo Actions: `DATABASE_URL`, `SUPABASE_URL`,
  `SUPABASE_SERVICE_ROLE_KEY`. Credenciais não foram exibidas.
- `SUPABASE_URL` foi corrigido para a URL raiz oficial do projeto existente.
- Validação aprovada: conexão PostgreSQL com SSL e `SELECT 1`; bucket privado;
  upload e leitura autenticados; acesso anônimo negado; objeto de teste removido.
- Evidência: https://github.com/matheusvhs/C317/actions/runs/36780705615
- Exemplos publicados na branch `feat/m4-infra-supabase`, sem credenciais reais.
- GitHub: `matheusvhs` tem acesso admin; `Stenishh`, `hfc10` e `AntonioAugustoo`
  têm acesso write. Membros da organização Supabase: pendente de confirmação.
- A validação pode ser executada manualmente e, após o merge, semanalmente às
  segundas-feiras, às 08:00 BRT.

## 1. Criar o PostgreSQL

1. Acesse https://supabase.com/dashboard na conta da equipe.
2. Selecione a organização e crie o projeto `c317-observatorio-turismo`.
3. Use o plano gratuito se disponível e a região de São Paulo se disponível.
   Se a conta exigir contratação, combine o custo antes de continuar.
4. Gere e guarde a senha do banco em um gerenciador de senhas.
5. Aguarde o projeto ficar disponível. Em **Connect > Session pooler**, copie
   a conexão PostgreSQL. Esse modo atende ambientes com IPv4, como runners do CI.
6. Preencha a senha na URL, codificando caracteres especiais como componente de URL,
   e configure `sslmode=require`. Guarde como `DATABASE_URL`.

A criação do projeto provisiona o banco; os schemas `app` e `serving` e suas
tabelas serão criados pelas migrações do back-end conforme `docs/modelo-dados.md`.

## 2. Criar o Storage

Escolha inicial: Supabase Storage, para usar a mesma infraestrutura do banco.

1. Em **Storage**, crie um bucket **privado** chamado `c317`.
2. Organize os objetos com os prefixos `landing/`, `delta/` e `relatorios/`.
   Prefixos são parte do nome do objeto; não precisam de arquivos reais para existir.
   Se desejar visualizá-los já no painel, crie as três pastas pelo painel.
3. Em **Settings > API / API Keys**, obtenha a URL do projeto e a chave
   `service_role` para o servidor. Nunca exponha essa chave no front-end.
4. Preencha `SUPABASE_URL` e `SUPABASE_SERVICE_ROLE_KEY` nos ambientes privados.
5. PDFs públicos serão disponibilizados pela API através de URLs assinadas;
   mantenha o bucket privado para proteger também os uploads e os dados do pipeline.

## 3. Cadastrar secrets no GitHub

É necessário acesso de administração ao repositório ou permissão equivalente.
Em `matheusvhs/C317`, abra **Settings > Secrets and variables > Actions**.
Cadastre como **Repository secrets**:

| Nome | Valor |
|---|---|
| `DATABASE_URL` | Conexão PostgreSQL completa com SSL |
| `SUPABASE_URL` | URL do projeto |
| `SUPABASE_SERVICE_ROLE_KEY` | Chave do servidor para Storage |

Em **Repository variables**, cadastre os valores não secretos:

| Nome | Valor |
|---|---|
| `SUPABASE_STORAGE_BUCKET` | `c317` |
| `STORAGE_LANDING_PREFIX` | `landing/` |
| `STORAGE_DELTA_PREFIX` | `delta/` |
| `STORAGE_REPORTS_PREFIX` | `relatorios/` |

Alternativa pelo GitHub CLI: execute `gh auth login` se necessário e use os
comandos abaixo. Cada comando solicita o valor por entrada interativa oculta;
não coloque valores secretos diretamente na linha de comando.

```bash
gh secret set DATABASE_URL --repo matheusvhs/C317
gh secret set SUPABASE_URL --repo matheusvhs/C317
gh secret set SUPABASE_SERVICE_ROLE_KEY --repo matheusvhs/C317
gh variable set SUPABASE_STORAGE_BUCKET --body c317 --repo matheusvhs/C317
gh variable set STORAGE_LANDING_PREFIX --body landing/ --repo matheusvhs/C317
gh variable set STORAGE_DELTA_PREFIX --body delta/ --repo matheusvhs/C317
gh variable set STORAGE_REPORTS_PREFIX --body relatorios/ --repo matheusvhs/C317
gh secret list --repo matheusvhs/C317
gh variable list --repo matheusvhs/C317
```

Os workflows futuros precisam mapear `secrets.*` e `vars.*` para as variáveis de
ambiente dos jobs. Secrets de Actions não configuram automaticamente a hospedagem da API.

## 4. Validar e compartilhar

1. Confirme uma conexão com SSL e execute `SELECT 1` no PostgreSQL com a URL configurada.
2. Envie e leia um arquivo de teste sem dados pessoais em `landing/` pelo cliente
   do servidor; confirme também que acesso anônimo ao objeto é negado.
3. Confirme os nomes dos secrets e variables no GitHub, sem imprimir seus valores.
4. Copie cada `.env.example` para `.env` e preencha localmente. `.env` já está ignorado.
5. Identifique os membros e suas funções antes de conceder acessos. Prefira contas
   individuais na organização, com as permissões necessárias à função.
6. Compartilhe credenciais necessárias pelo cofre de senhas da equipe ou canal
   privado autorizado. Não coloque senhas em issues, commits ou chats públicos.
7. Marque o checklist somente depois de verificar cada recurso real.

## Referências

- Conexão: https://supabase.com/docs/guides/database/connecting-to-postgres
- Buckets: https://supabase.com/docs/guides/storage/buckets/fundamentals
- Chaves: https://supabase.com/docs/guides/api/api-keys
- Secrets: https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions
