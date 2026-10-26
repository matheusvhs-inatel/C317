# Backend de relatórios — UC08 / #35

Complementa o formulário do PR #88 e depende da autenticação da #28. A montagem do formulário
na sessão do painel continua na #29. Não altera a listagem e o download públicos existentes.

## Recebimento

`POST /api/v1/admin/relatorios`, `Authorization: Bearer <JWT>`, multipart/form-data:

| Campo | Validação do servidor |
|---|---|
| `numero` | Inteiro de 1 a 2147483647; único em conjunto com o ano |
| `ano` | Inteiro entre 1900 e 2100 |
| `titulo` | Texto obrigatório, sem espaços nas pontas, até 250 caracteres |
| `resumo` | Opcional, até 5000 caracteres; vazio vira `null` |
| `tags` | String JSON com array de até 20 temas; cada tema tem 1 a 80 caracteres após aparar espaços; sem repetições, inclusive por diferença só de caixa |
| `arquivo` | PDF legível, com páginas, sem criptografia; MIME `application/pdf` ou `application/octet-stream` |

O limite padrão é **10 MiB**, configurável por `RELATORIO_MAX_BYTES` até 50 MiB. O conteúdo
é validado com pypdf; renomear outro arquivo para `.pdf` não o torna válido.

`admin` e `editor` podem enviar. Sucesso **201** com `{"id": 123}` confirma o recebimento,
não que o relatório já esteja público. Erros: 401/403 (sessão/permissão), 409 (ano/número
duplicados), 413 (tamanho), 415 (PDF inválido), 422 (metadados), 502 (Storage), 503 (banco/configuração).
Os formatos constam no OpenAPI e nos tipos gerados do front.

O servidor usa o bucket privado configurado por `SUPABASE_STORAGE_BUCKET`, com `SUPABASE_URL`
e `SUPABASE_SERVICE_ROLE_KEY` somente no servidor. O caminho é
`STORAGE_REPORTS_PREFIX/<UUID>.pdf` (padrão `relatorios/`), sem aproveitar o nome informado
pelo navegador e sem sobrescrever objetos existentes.

## Persistência e auditoria

As tabelas já existem na migração 0001. A API reserva a chave única `(ano, numero)` no banco,
envia o objeto e confirma `app.relatorio` junto com um evento `recebeu` em `app.auditoria`.
O evento registra usuário, ID, número, ano, tamanho e SHA-256 do PDF. Usuário e autoria vêm
da sessão, não dos campos do formulário.

Se a auditoria falhar antes do commit, o banco faz rollback e o servidor tenta remover o PDF
cuja criação foi confirmada. Falha nessa compensação deixa um aviso com o caminho para
conciliação. Em timeout do Storage ou perda da confirmação do commit, o resultado pode ser
incerto: o objeto é preservado para não apagar um PDF já confirmado no banco. O operador deve
conferir `app.relatorio.url_pdf` e o caminho registrado antes de remover qualquer objeto órfão.
O cliente recebe erro sem a chave do Storage ou detalhes da conexão.

## Publicação assíncrona

O próximo pipeline agendado (atualmente a cada 6 horas), ou uma execução manual em Actions,
espelha os relatórios. O endpoint não executa dbt nem grava diretamente em `serving`.

O publisher adquire um lock transacional e lê uma única fotografia dos campos públicos de
`app.relatorio`. Combina esse conteúdo com o checksum do gold; mudanças só nos PDFs/metadados
também invalidam o checksum. Sem mudanças, retorna sem nova versão. Com mudanças:

1. Recarrega indicadores, séries e cards a partir do gold.
2. Recarrega `serving.relatorio` a partir do snapshot de `app.relatorio`.
3. Registra uma versão única e eventos `publicou` para relatórios novos ou alterados, com a
   autoria original e o identificador dessa versão.
4. Confirma tudo em uma transação; falha em qualquer passo preserva a versão pública anterior.

`serving.relatorio` passa a ser um espelho exato: inclusive vazio quando `app.relatorio` está
vazio. Na primeira execução, o relatório fictício do seed sai se não tiver correspondente em
`app`. O campo `linhas` de `serving.versao` continua contando os pontos da série. O checksum
final e o carimbo de publicação são calculados pelo publisher; `gold.pub_versao` continua sendo
a base dos indicadores. `--forcar` segue disponível.

## Validação reproduzível

Os testes HTTP usam SQLite isolado e um servidor HTTP que simula upload, remoção e links
assinados do Supabase. Para exercitar também as migrações e a transação real no PostgreSQL TLS:

```bash
docker compose -f scripts/relatorios/compose.yml up -d --build --wait
cd apps/api
TEST_DATABASE_URL='postgresql://teste:teste-local-descartavel@127.0.0.1:15435/c317_relatorios_test?sslmode=require' python -m pytest -q tests/test_publicacao_relatorios.py
```

No PowerShell, defina `$env:TEST_DATABASE_URL` e execute `.venv/Scripts/python.exe -m pytest ...`.
Ao terminar, na raiz: `docker compose -f scripts/relatorios/compose.yml down --volumes`.
O teste só aceita esse banco local descartável; nunca deve receber a URL do Supabase da equipe.

O CI inclui **Publicação de relatórios (PostgreSQL)** com upload → publicação → listagem →
download, metadados alterados, rollback, auditoria e concorrência. O Storage usado no teste é
simulado; a validação com o bucket real e a tela montada deve ocorrer na integração de #88/#29.
