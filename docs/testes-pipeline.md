# Qualidade do gold e rollback do publisher (#41)

Os testes em `data/publish/tests/` executam o dbt e o publisher reais com dados
fictícios. A entrega amplia as regras em `data/models/gold/_gold.yml` e verifica
os fluxos alternativos A1 e A2 do UC10, mantendo a publicação anterior quando o
processamento ou a materialização falham (ADR-003).

## Cenários

| Requisito | Verificação |
|---|---|
| Relacionamentos no gold | Períodos dos fatos, séries e cards pertencem a `dim_periodo`; fatos de hospedagem referenciam `dim_estabelecimento`; fatos por setor referenciam `dim_setor` |
| Valores aceitos | Contagens não negativas, ocupação entre 0 e 100, periodicidade mensal/anual e campos obrigatórios preenchidos |
| Regras capazes de detectar erros | `test_gold.py` altera cópias do gold com relacionamentos inexistentes, valores inválidos e nulos; exige falha dos testes correspondentes no `run_results.json` |
| Entrada ilegível | CSV com bytes inválidos para UTF-8 provoca falha no `dbt build`; a execução é registrada como falha, sem alterar a publicação nem criar auditoria de sucesso |
| Falha durante a materialização | Seis casos interrompem a publicação em série, cards, relatórios, auditoria, conclusão da execução e atualização do upload |
| Versão anterior preservada | Comparação das cinco tabelas de `serving`, incluindo valores, fontes, timestamps, PDFs e histórico de versões; auditoria, upload e execução também são comparados antes do callback de falha |
| Publicação normal e reexecução | Fixtures são publicados; repetir o mesmo conteúdo não cria versão nem auditoria adicionais |

As falhas de materialização são constraints temporárias do banco de teste. O
publisher já apagou ou carregou tabelas quando elas são disparadas. Os testes
exigem a exceção da constraint esperada e conferem o rollback integral, inclusive
quando o erro ocorre depois da inserção da versão e dos eventos de auditoria.
O callback de falha pode atualizar o acompanhamento em `app`; `serving` continua
idêntico à publicação anterior.

Uma linha com valor inválido não equivale a um arquivo ilegível. A validação do
silver continua enviando essas linhas à quarentena com `WARN`, sem impedir a
publicação das linhas válidas. Os fixtures mantêm suas seis rejeições esperadas.
Não foi adotado `--warn-error` nem alterada a política de aceitação de planilhas.

## Execução local

Use Python 3.12 ou 3.13 e Docker. Na raiz do repositório:

```powershell
python -m venv data/.venv
data/.venv/Scripts/python.exe -m pip install -r data/requirements.txt -r apps/api/requirements-dev.txt
docker compose -f scripts/relatorios/compose.yml up -d --build --wait

$env:TEST_DATABASE_URL = 'postgresql://teste:teste-local-descartavel@127.0.0.1:15435/c317_relatorios_test?sslmode=require'
data/.venv/Scripts/python.exe -m pytest -q data/publish/tests
Remove-Item Env:TEST_DATABASE_URL

docker compose -f scripts/relatorios/compose.yml down --volumes
```

No Linux/macOS, use `data/.venv/bin/python` e defina a variável com `export`.
Sem `TEST_DATABASE_URL`, somente os oito cenários dependentes de PostgreSQL são
ignorados. Os testes do gold continuam executando o dbt.

Cada cenário usa uma cópia temporária do projeto dbt, dos CSVs e do DuckDB.
Nenhum modelo nem arquivo de landing do checkout é alterado. A telemetria do dbt
fica desativada nas chamadas dos testes.

A fixture de PostgreSQL aceita somente host `localhost` ou `127.0.0.1`, porta
`15435` e banco administrativo `c317_relatorios_test`. Cria outro banco aleatório
`c317_pipeline_test_<uuid>` por cenário, aplica as migrações Alembic reais e o
remove ao terminar, inclusive se houver falha. A conexão administrativa não
recebe migrações nem limpeza de tabelas. As credenciais do exemplo são exclusivas
do container local e o usuário precisa de `CREATEDB`.

## CI e evidências

Os checks existentes executam a entrega:

- **dbt build**: scripts do pipeline, cenários de qualidade do gold e build dos
  fixtures. Os oito casos de PostgreSQL são ignorados neste job.
- **Publicação de relatórios (PostgreSQL)**: mantém a suíte da API e acrescenta
  os oito cenários do pipeline, com PostgreSQL 17 e TLS.
- **API e lint**: inclui a verificação Ruff dos novos arquivos Python.

Os artefatos **testes-dbt** e **testes-pipeline**, retidos por 14 dias, contêm
resultados JUnit, `run_results.json` e logs do dbt. Alguns resultados do dbt têm
falhas intencionais: os cenários de corrupção e de CSV ilegível só passam no
pytest quando essas falhas são detectadas. O resultado consolidado está no XML
e nos logs do pytest.

Os testes não usam Supabase, Storage remoto nem credenciais de produção. Não há
mudança de schema, contrato da API, front-end ou implementação do publisher.
