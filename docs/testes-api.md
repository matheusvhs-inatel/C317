# Testes da API — unidade e integração com PostgreSQL (#40)

A suíte em `apps/api/tests/` combina testes rápidos com SQLite e integração com
PostgreSQL 17 descartável. O banco de integração recebe as migrações Alembic reais;
as tabelas não são recriadas a partir de modelos simplificados. Cada teste limpa
seus dados e usa uma sessão SQLAlchemy por requisição.

## Cenários

| Requisito da #40 | Onde é exercitado |
|---|---|
| Rotas públicas: filtros, lista vazia e formato da resposta | `test_consultas_publicas.py` executa os mesmos casos em SQLite e PostgreSQL; `test_api_postgres.py` cobre ano e tags (`ANY` sobre `text[]`) dos relatórios |
| Login e proteção administrativa | `test_auth.py` cobre JWT e permissões; `test_api_postgres.py` faz login real com Argon2, usa o token para enviar uma planilha e confirma a revogação por conta inativa |
| Upload válido/inválido e hash duplicado | `test_uploads_recebimento.py` cobre layouts e falhas; `test_api_postgres.py` verifica persistência, ausência de gravação em recusas e a restrição de hash único, inclusive com envios concorrentes |
| Solicitação de publicação | `test_publicacao_uploads.py` cobre os retornos e falhas; `test_api_postgres.py` mantém a linha bloqueada no PostgreSQL até observar duas solicitações aguardando, depois exige um 202, um 409 e apenas um disparo |
| Publicação, rollback e download | `test_publicacao_relatorios.py` executa o publisher e verifica a troca atômica de `serving`, auditoria, estado das execuções e download do PDF |

O Storage é um servidor HTTP local com objetos em memória. Os testes passam pelo
adaptador HTTP da aplicação, mas não acessam o Supabase. O disparo do GitHub Actions
é simulado: os testes não executam o pipeline remoto. O publisher é executado
localmente pelos testes de integração, com dados de exemplo.

## Execução local

Na raiz do projeto, instale `apps/api/requirements-dev.txt` no ambiente virtual da
API e suba o banco com Docker:

```powershell
apps/api/.venv/Scripts/python.exe -m pip install -r apps/api/requirements-dev.txt
docker compose -f scripts/relatorios/compose.yml up -d --build --wait
```

Em `apps/api`, execute:

```powershell
$env:TEST_DATABASE_URL = 'postgresql://teste:teste-local-descartavel@127.0.0.1:15435/c317_relatorios_test?sslmode=require'
.venv/Scripts/python.exe -m pytest -q tests --cov --cov-config=.coveragerc --cov-report=term-missing --cov-report=xml:coverage.xml --cov-report=html:htmlcov
Remove-Item Env:TEST_DATABASE_URL
```

No Linux/macOS, use `.venv/bin/python` e defina a mesma variável com `export`.
Sem `TEST_DATABASE_URL`, os testes dependentes do PostgreSQL são marcados como
ignorados; os testes rápidos continuam executando. O CI define a variável para
executar também a integração.

Ao terminar, na raiz:

```powershell
docker compose -f scripts/relatorios/compose.yml down --volumes
```

A fixture aceita somente `postgresql://` com host `127.0.0.1` ou `localhost`, porta
`15435` e banco de conexão `c317_relatorios_test`. Essa conexão é usada somente para
criar um banco novo, com nome aleatório `c317_api_test_<uuid>`, exclusivo da sessão.
As migrações e a limpeza entre casos ocorrem nesse banco novo, removido ao fim da
suíte mesmo em caso de falha. Nenhuma tabela do banco informado na URL é alterada.
O usuário de teste precisa de `CREATEDB`, já disponível nos containers descritos
aqui. As credenciais acima são fictícias e exclusivas desse container.

## CI e cobertura

O check existente **Publicação de relatórios (PostgreSQL)** agora executa toda a
suíte da API. O GitHub Actions cria um service container `postgres:17`, aguarda o
healthcheck e habilita TLS com certificado de teste, mantendo `sslmode=require`
também nas chamadas reais do publisher. O serviço é removido automaticamente ao
fim do job. O Compose continua sendo a forma de reproduzir o ambiente localmente.

O `pytest-cov` registra cobertura de linhas e de desvios de execução da API, com
configuração em `apps/api/.coveragerc`. O escopo inclui módulos, routers, serviços,
schemas, modelos e scripts da API; exclui testes, ambiente virtual e migrações.
As migrações são aplicadas em subprocesso e sua cobertura não é contabilizada.
O código do pipeline tem seus próprios testes e não entra no percentual da API.

O percentual e a tabela por arquivo aparecem nos logs e no resumo do job. O
artefato **cobertura-api**, retido por 14 dias, contém `coverage.xml` e o relatório
HTML (`htmlcov/index.html`), inclusive quando há falha nos testes. Não foi definido
um percentual mínimo obrigatório: a issue pede o relatório, sem estabelecer uma
meta. Os relatórios locais são ignorados pelo Git.

Referências: [service containers do GitHub Actions](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers)
e [relatórios do pytest-cov](https://pytest-cov.readthedocs.io/en/latest/reporting.html).
