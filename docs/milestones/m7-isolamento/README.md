# Isolamento do plano analítico — #44

Executado em 16/10/2026. Banco PostgreSQL 17 com TLS, API FastAPI, portal Next.js em build de
produção, dbt e publisher reais. Todos os serviços são locais e descartáveis. Sem uso de
Supabase, secrets ou interrupção de workflows da equipe.

## Cenários verificados

1. Migrações Alembic → `dbt build` com fixtures → publisher: 25 linhas em `serving.serie`.
2. Um modelo dbt consultando tabela inexistente falha. O publisher não é executado.
3. Um processo real de `dbt build` é interrompido com SIGTERM após concluir pelo menos um modelo; o log registra os modelos iniciados e concluídos antes da interrupção.
4. Uma publicação com FK inválida falha no COPY, depois dos DELETEs da transação; há rollback.
5. A reexecução com checksum igual não cria outra publicação.

Após **cada** falha/interrupção, todas as respostas de health, catálogo, série de visitantes,
resumo, relatórios e meta são comparadas integralmente com o estado anterior. Página inicial
e `/series` continuam respondendo HTTP 200. As respostas mantêm versão, valores, fonte e
última atualização. O banco fica disponível: o teste derruba o processamento, não o serving.

Resultado: **PASS nos cinco cenários**. No navegador após os testes, desktop e mobile ainda
mostram a versão `20261017021135-ae2e7279` e a tabela do gráfico (475 e 493 vínculos nas fixtures).

- [Saídas das etapas reais](execucao.log).
- [Respostas antes/depois e hash](resultado.json).
- [Verificação do navegador](navegador.json).
- [Portal após as falhas — desktop](portal-apos-falhas-desktop.png) e
  [mobile](portal-apos-falhas-mobile.png).

## Reproduzir

Na raiz do repositório, com Docker e Compose disponíveis:

```bash
docker compose -f scripts/isolamento/compose.yml up -d --build banco api portal
docker compose -f scripts/isolamento/compose.yml run --rm --build verificar
# Opcional: conferir visualmente http://127.0.0.1:18080 e a API em :18081/docs.
docker compose -f scripts/isolamento/compose.yml down
```

O verificador sai com código diferente de zero em qualquer falha inesperada e grava os logs
em `docs/milestones/m7-isolamento/`. As senhas e certificados do Compose são fictícios,
exclusivos do teste. O PostgreSQL usa tmpfs: os dados são descartados ao recriar o container.
As portas 18080 e 18081 ficam restritas a loopback. Não reutilize este Compose em produção.

O script recusa uma conexão que não seja o serviço `banco` e a base `isolamento`. Não precisa
desabilitar o cron remoto nem conceder acesso a banco de produção para repetir a demonstração.
Screenshots anexados foram capturados separadamente com Chrome headless após o verificador;
o script Python verifica HTTP e conteúdo das consultas, não a renderização JavaScript.

Em Docker via VM, execute o checkout em uma pasta compartilhada com a VM para receber os
artefatos pelo bind mount. Caso contrário, mantenha o container com
`docker compose -f scripts/isolamento/compose.yml run --name c317-evidencias verificar`
e copie com `docker cp c317-evidencias:/evidencias/. docs/milestones/m7-isolamento/`.

## Limites

Comprova a separação dos processos locais e a persistência transacional da última publicação.
Não comprova disponibilidade da hospedagem, tolerância à queda do PostgreSQL, indisponibilidade
do Storage ou SLA do GitHub. O cenário de erro do publisher complementa a interrupção, pois
verifica também que uma tentativa de publicação não deixa o espelho parcialmente apagado.
