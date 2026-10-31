# Operação do Observatório do Turismo

Guia para a equipe da SMCELT e para quem presta suporte técnico. Revisado em 16/10/2026.
Repositório: [matheusvhs/C317](https://github.com/matheusvhs/C317).

## Antes de começar

O portal mostra a **última publicação concluída**. Um erro no processamento não deve tirar o
portal do ar nem substituir os números por uma publicação incompleta. Confira sempre a fonte
e a última atualização abaixo dos gráficos. A base atual é identificada como simulada;
não apresente esses números como estatísticas oficiais do município.

As URLs de produção estão na seção **No ar** do [README](../README.md).
Os serviços de API e front são configurados em contas distintas; secrets do GitHub não são
copiados automaticamente para a hospedagem.

## Publicar ou corrigir uma planilha

O painel administrativo está em implementação no M6 (#28–#33). Enquanto não estiver entregue,
solicite ao suporte o procedimento manual abaixo; não existe ainda um botão de publicação
operacional que este guia possa orientar a usar.

1. Separe somente dados agregados. Não envie nome de hóspede, documento, contato ou FNRH.
2. Escolha o tipo: hospedagem, emprego, empresas ou fluxo de visitantes. Os cabeçalhos e
   formatos estão no [layout da landing](../data/README.md#layout-de-cada-tipo).
3. Peça ao suporte para validar o arquivo e colocá-lo na pasta correspondente do bucket
   privado `c317`, em `landing/<tipo>/`, preservando o arquivo original. Uploads registrados
   pela API usam `<upload_id>__<nome-original>.csv`. Nunca invente um ID já existente.
4. O suporte abre **GitHub → Actions → Pipeline de dados → Run workflow** na branch `main`.
   Deixe `forcar` desmarcado. `upload_id` é informativo enquanto o fluxo do M6 não estiver
   integrado; preenchê-lo não seleciona um arquivo nem altera seu status automaticamente.
5. Aguarde a execução encerrar. Verde indica processamento concluído; confirme também a
   versão e o valor no portal. Sem mudanças, “Nada a publicar” é resultado normal.
6. Se houver linhas rejeitadas, abra os artefatos anexados ao run: `quarentena.csv` e
   `run_results.json`. Corrija o arquivo de origem, envie uma nova versão e repita.

Um upload mais recente corrige a mesma chave de período/estabelecimento ou período/CNAE.
Não apague arquivos antigos para corrigir um número. A landing é parte do histórico.
O processo também roda por agendamento a cada seis horas; não há garantia de execução imediata.

## Publicar um relatório PDF

A publicação administrativa de PDFs (#35) ainda não está entregue. A consulta pública já
lista relatórios e oferece o download por link temporário. Não torne o bucket público.

Até a entrega do painel, encaminhe ao suporte: PDF final, número, ano, título, resumo e temas.
O fluxo previsto é guardar o PDF no prefixo `relatorios/` e seus dados em `app.relatorio`;
o publisher deverá espelhar em `serving.relatorio` na publicação. O publisher atual ainda
não faz esse espelhamento: subir um PDF no bucket, sozinho, **não o publica no portal**.
Não escreva diretamente em `serving.relatorio` para contornar essa dependência.

Ao receber o painel: entre com conta individual, confira os metadados, envie o PDF e confirme
o relatório na listagem pública e no download. Se a opção não existir, mantenha o chamado com
o suporte; não distribua a chave de servidor como alternativa.

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| Pipeline vermelho, portal funciona | Preserve a versão pública. Abra o run, identifique a etapa e envie o link ao suporte. Corrija o arquivo se for validação. |
| “Nada a publicar” | O conteúdo é igual ao publicado. Confira a atualização; não force uma versão sem motivo. |
| Linhas rejeitadas | Leia `quarentena.csv`, corrija o arquivo e envie uma nova versão. Um WARN de dados simulados pode ser intencional; um teste com erro bloqueia a publicação. |
| Portal abre, dados não carregam | Verifique `/health` e `/api/v1/meta/atualizacao`. O primeiro não consulta o banco; meta com 200 confirma publicação, 404 significa ausência de publicação. 5xx pede investigação. |
| PDF não baixa | Tente novamente pela listagem, pois o link assinado expira. Se persistir, informe o relatório; o suporte confere existência do objeto e configuração do Storage. |
| Toda a API está fora | Suporte verifica logs da hospedagem, configuração do banco e último deploy. Acesso ao portal sozinho não comprova saúde da API. |
| Publicação incorreta concluída | Suspenda novos envios, registre o problema e corrija pela origem. Não apague `app.*`, a landing ou versões para “voltar”. |

O workflow **Health check** (`.github/workflows/health-check.yml`) consulta a API, a data da
publicação e o portal a cada dez minutos. Consulte seu histórico para identificar o início da
falha e confira as notificações do GitHub.

Para solicitar suporte, informe horário, tela/arquivo, resultado esperado, versão mostrada e
link do run. Anexe print sem senha, token, dados pessoais ou URL assinada. Não copie `.env`.
Se não houver responsável de plantão definido, abra uma issue no repositório e atribua à
coordenação técnica. Cadastro de contatos e escala deve ficar no cofre/registro privado da equipe.

## Acessos e contas

| Recurso | Onde fica | Acesso necessário |
|---|---|---|
| Código, issues e workflows | Organização/conta do repositório no GitHub | Conta individual com permissão adequada; Matheus administra o repositório |
| Banco e bucket privado | Projeto Supabase da equipe | Membro autorizado da organização |
| API | Serviço configurado no Render pela #25 | Membro autorizado da conta de hospedagem |
| Portal | Projeto Vercel `apps/web`, pela #25 | Membro autorizado da conta de hospedagem |
| Senhas e credenciais | Cofre privado adotado pela equipe | Acesso individual; nunca no repositório |

Os nomes dos secrets do GitHub podem ser conferidos sem ver seus valores em **Settings →
Secrets and variables → Actions**: `DATABASE_URL`, `SUPABASE_URL` e
`SUPABASE_SERVICE_ROLE_KEY`. As chaves S3 do spike são separadas: `S3_ACCESS_KEY_ID` e
`S3_SECRET_ACCESS_KEY`; não são necessárias para o publisher atual. Na hospedagem da API,
configure os valores equivalentes e CORS. No front, `NEXT_PUBLIC_API_URL` é pública;
nenhuma chave privilegiada pode ter prefixo `NEXT_PUBLIC_`.

Além dos secrets, preserve as variáveis de Actions: `SUPABASE_STORAGE_BUCKET`,
`STORAGE_LANDING_PREFIX`, `STORAGE_REPORTS_PREFIX`, `STORAGE_DELTA_PREFIX`, `API_URL` e
`FRONT_URL`. Sem `API_URL`, o Health check não executa.

Ao trocar de equipe, conceda acesso às contas existentes, teste com os sucessores e depois
remova os acessos de quem saiu. Se uma credencial vazou, o administrador deve revogá-la,
substituí-la em todos os ambientes consumidores e executar a validação de infraestrutura.
Credenciais não são recuperáveis a partir dos secrets do GitHub: mantenha o original no cofre.

## Backup e recuperação

Combine com o suporte uma rotina diária e uma cópia adicional antes de migração ou operação
de manutenção. Guarde cópias criptografadas fora da conta que hospeda o sistema, com data,
responsável e prazo de retenção definido pela SMCELT. Faça um ensaio de restauração a cada mês.
Esses são procedimentos operacionais propostos; este documento não cria um agendamento de backup.

No plano Free, mantenha exportações próprias; não presuma recuperação pelo painel. O backup
do PostgreSQL contém metadados do Storage, mas **não contém os arquivos do bucket**.
Copie separadamente landing, PDFs e, quando adotado, Delta, com caminhos e checksums.
Referência: [backups do Supabase](https://supabase.com/docs/guides/platform/backups).

O que precisa ser protegido:

- `app.*`: usuários, uploads, relatórios, auditoria e execuções; é a fonte transacional.
- `serving.*`: última versão pública; pode ser reconstruída, mas a cópia acelera a recuperação.
- Arquivos do bucket, versão do código e revisão Alembic correspondente ao backup.
- Contas, permissões e credenciais, guardadas separadamente no cofre.

Em um incidente, peça ao suporte para restaurar primeiro em **um banco novo e isolado**.
Confira contagens, versão e consultas públicas; confira também os PDFs e a landing.
Somente após validação, combine uma janela e aponte a API para o banco recuperado. Suspenda
publicação e migrações durante a troca. Preserve a origem e os backups até a recuperação ser aceita.

### Apêndice para o suporte técnico

Use cliente PostgreSQL compatível com a versão do servidor. Configure conexões privadas
`c317-producao` e `c317-recuperacao` em `pg_service.conf`, com TLS e senha fora do shell,
em `.pgpass` protegido (permissão 0600) ou cofre. Não coloque DSN/senha em comandos, prints
ou arquivos versionados. A conexão de recuperação deve apontar para um banco vazio separado.

```bash
# Executar em uma pasta privada de backup, fora do repositório.
pg_dump --dbname='service=c317-producao' --format=custom \
  --schema=app --schema=serving --file=observatorio.dump
pg_restore --list observatorio.dump > inventario.txt
psql 'service=c317-producao' -Atc 'SELECT version_num FROM public.alembic_version' > revisao-alembic.txt
shasum -a 256 observatorio.dump > observatorio.dump.sha256

# Conferir checksum e restaurar somente no banco novo previamente criado.
shasum -a 256 -c observatorio.dump.sha256
pg_restore --dbname='service=c317-recuperacao' --no-owner --no-acl \
  --single-transaction --exit-on-error observatorio.dump
psql 'service=c317-recuperacao' -c 'SELECT count(*) FROM app.usuario'
psql 'service=c317-recuperacao' -c 'SELECT count(*) FROM serving.serie'
psql 'service=c317-recuperacao' -c 'SELECT versao, gerado_em FROM serving.versao ORDER BY gerado_em DESC LIMIT 1'
```

Este dump é limitado aos schemas da aplicação; não migra configurações do projeto, roles,
senhas ou serviços gerenciados do Supabase. Reaplique grants com menor privilégio e preserve
o isolamento dos schemas. A tabela `public.alembic_version` não entra no dump: compare a
revisão registrada com o código e só então recrie o controle de migração com `alembic stamp`
na revisão validada, antes de aplicar migrações posteriores. Nunca marque uma revisão sem
conferir a estrutura restaurada. Teste com a API apontada ao destino antes de trocar produção.

## Adicionar um indicador

Solicite ao responsável de dados uma alteração por PR, com revisão de outro integrante:

1. Defina nome, unidade, periodicidade, fonte e metodologia com a SMCELT.
2. Acrescente uma linha em `data/seeds/indicadores.csv` e o cálculo em
   `data/models/gold/publicacao/pub_serie.sql`.
3. Execute `dbt build` e confira catálogo, série, resumo e qualidade dos dados.
4. Depois da revisão e merge, publique pelo workflow e confira o portal.

A API e o front leem o catálogo genericamente. Não insira somente uma linha em
`serving.indicador`: ela seria apagada na próxima publicação, pois `serving` é um espelho.

## Conferência periódica

Diariamente: Health check verde, última atualização, estado do último pipeline e sucesso do backup.
Semanalmente: workflow **Validar infraestrutura**, download de um PDF e revisão de incidentes.
Mensalmente e antes da troca de gestão: ensaio de restauração, revisão de acessos e conferência
das contas/contatos privados. Após mudança de versão, revalide este guia e os links do README.

## Segurança do painel (#103)

Antes do deploy, aplicar `alembic upgrade head` e verificar que há uma única head; a integração
com a migração paralela da #102 requer revisão de merge se ambas forem incorporadas.
Configurar JWT_SECRET igual entre instâncias e os parâmetros de login documentados em
[seguranca-103.md](seguranca-103.md). Não usar o endereço enviado pelo cliente como origem:
somente cadastrar LOGIN_TRUSTED_PROXIES depois de comprovar o proxy com o operador.
O padrão ignora X-Forwarded-For e pode agregar usuários no mesmo peer do Render.

Sessões são apenas em memória: refresh exige login. 429 informa Retry-After; não resetar
contadores para contornar um ataque sem analisar o contexto. PDFs são baixados como anexos,
mas não sanitizados. Não abrir arquivos suspeitos no ambiente operacional.

Coordenar as verificações de grants/RLS, Storage privado, TLS, branch/CI, logs/artefatos e backup
com o operador conforme #104 (prazo 30/10/2026). O relatório somente leitura
`scripts/auditar_seguranca.py` deve receber API_DATABASE_URL e PUBLISHER_DATABASE_URL em ambiente
seguro, sem imprimir essas variáveis. Nenhuma evidência de produção foi assumida nesta entrega.

## Credenciais de banco separadas (privilégio mínimo)

A API e o publisher usam credenciais distintas criadas por `scripts/privilegios.sql`
(issue #109). O operador executa uma vez por ambiente, com a credencial administrativa:

```bash
psql "$DATABASE_URL_ADMIN" -v senha_api='<gerada>' -v senha_publisher='<gerada>' \
  -f scripts/privilegios.sql
```

- `api_app` — `DATABASE_URL` da API no Render: lê `serving.*` e `app.usuario`;
  escreve upload, relatorio, auditoria, execucao_pipeline e login_limits.
- `publisher` — `DATABASE_URL` do secret do Actions: escreve `serving.*` e registra
  acompanhamento (upload, execucao_pipeline, auditoria).
- A credencial administrativa (`postgres`) fica restrita a migrações e ao script
  `criar_usuario.py`; não é configurada em nenhum serviço.

Após trocar as URLs, reexecutar `scripts/auditar_seguranca.py` com as duas credenciais
efetivas e conferir `bypass_rls=false` e grants reduzidos. Migrações que criem tabelas
exigem novo GRANT (ver cabeçalho do script).

### Secrets de banco no Actions

- `DATABASE_URL` → `publisher` (pipeline de dados e verificação de publicação).
- `DATABASE_URL_ADMIN` → `postgres` (somente o workflow Migrar banco — `alembic
  upgrade` precisa de CREATE; o publisher não pode migrar por desenho).
