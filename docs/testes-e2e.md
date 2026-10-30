# E2E do portal público — entrega parcial da #42

Esta entrega cobre **UC02, UC03 e UC05**, com Playwright Test e Chromium. A #42
continua aberta: o fluxo administrativo **login → upload → solicitar publicação →
acompanhar execução** permanece pendente para a contribuição do Henrique. Os dois
responsáveis continuam na issue.

## O que é verificado

| Caso | Verificação pelo navegador |
|---|---|
| UC02 — filtros | Alterar período/setor chama a API real, atualiza gráfico e tabela e mantém o recorte ao recarregar o link; redefinir restaura a série |
| UC02 — recorte vazio | A combinação sem dados mostra a explicação, não oferece exportação e permite limpar os filtros |
| UC02 — indicador sem publicação | O catálogo permite escolher o indicador e a interface informa a ausência de publicação |
| UC03 — CSV | O download contém somente o recorte escolhido, com BOM UTF-8, cabeçalho, valor com vírgula decimal, fonte, atualização e licença |
| UC05 — PDF | Os filtros de ano/tema selecionam o relatório; o link chama a API, que redireciona para o Storage local, e os bytes baixados correspondem ao PDF esperado |

`apps/web/playwright.config.ts` configura o Chromium e sobe um build de produção
do portal na porta **3020**, com `NEXT_PUBLIC_API_URL` definido antes do build.
`e2e/fixtures.ts` inicia a API na porta **8125** e confirma a identidade exclusiva
da execução antes dos testes. Servidores já existentes nessas portas não são
reutilizados.

O sandbox `e2e/api_server.py` carrega o `main.app` real e usa as sessões e rotas da
aplicação. A conexão de teste é restrita ao PostgreSQL local na porta **15435**, banco
`c317_relatorios_test`. Ela serve apenas para criar outro banco com nome aleatório
`c317_e2e_<uuid>`, receber as migrações Alembic e os dados fictícios. O banco novo é
removido ao terminar; nenhuma tabela do banco da conexão administrativa é alterada.
O usuário de teste precisa de `CREATEDB`, disponível no Compose usado abaixo.

O Storage é um servidor HTTP local em memória, com porta alocada pelo sistema. A
API usa seu adaptador HTTP real para assinar o link; o navegador recebe o PDF desse
servidor. Supabase, Vercel e GitHub Actions não são acessados pelos cenários. Não há
interceptação de respostas da API no navegador: pedidos a outros destinos são
bloqueados e fazem o teste falhar. Os service workers ficam desabilitados no
contexto de teste para que caches do PWA não substituam as consultas reais.

## Execução local

Pré-requisitos: Node.js/npm, Python com as dependências da API e Docker em execução.
Na raiz do repositório, instale as dependências da API no ambiente virtual e suba o
PostgreSQL descartável:

```powershell
apps/api/.venv/Scripts/python.exe -m pip install -r apps/api/requirements.txt
docker compose -f scripts/relatorios/compose.yml up -d --build --wait
```

Em `apps/web`:

```powershell
npm ci
npx playwright install chromium
npm run test:e2e
npm run test:e2e:report
```

O ambiente virtual padrão é `apps/api/.venv`: `Scripts/python.exe` no Windows ou
`bin/python` no Linux/macOS. Para usar outro interpretador, defina `E2E_PYTHON`.
`E2E_DATABASE_URL` permite informar a senha do container de testes, mantendo a
restrição de host local, porta e nome de banco. O padrão usa as credenciais
fictícias do Compose e `sslmode=require`.

A API recebe EOF na entrada padrão para encerrar normalmente e remover o banco,
inclusive quando um cenário falha. Uma interrupção forçada do processo pode
impedir a limpeza; ao terminar, remova o container descartável na raiz:

```powershell
docker compose -f scripts/relatorios/compose.yml down --volumes
```

A suíte usa **um worker**, pois os servidores usam portas fixas. Cada cenário tem
um contexto de navegador novo e consulta os mesmos dados fictícios, sem alterá-los.

## Evidências e CI

O workflow `.github/workflows/e2e.yml` executa o check **E2E público (Playwright)**
nos PRs. Instala o Chromium e as dependências do sistema, sobe o PostgreSQL TLS,
executa a suíte e encerra o banco com `if: always()`.

O artefato **e2e-publico**, retido por 14 dias, contém o relatório HTML
(`playwright-report/index.html`), screenshots dos cenários e os CSV/PDF baixados.
Falhas também produzem trace e vídeo. Localmente, os mesmos arquivos ficam em
`apps/web/playwright-report/` e `apps/web/test-results/`, ignorados pelo Git.

## Continuação da #42

O PR desta entrega deve usar **`Refs #42`**, sem fechar a issue. Permanecem para o
Henrique os cenários de autenticação no painel, envio de planilha, solicitação de
publicação e acompanhamento da execução, incluindo sua execução no CI. Já existem
scripts administrativos em `apps/web/scripts/` que podem servir de referência;
eles não são declarados como cobertos por esta suíte pública.

Referências: [servidor local do Playwright](https://playwright.dev/docs/test-webserver),
[fixtures](https://playwright.dev/docs/test-fixtures) e
[downloads](https://playwright.dev/docs/downloads).
