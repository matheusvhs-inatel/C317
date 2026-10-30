# Modelo de ameaças — Observatório do Turismo de SRS (C317)

## Escopo e evidências

Este modelo cobre o repositório [matheusvhs/C317](https://github.com/matheusvhs/C317) inteiro,
incluindo aplicação, pipeline e infraestrutura versionada. Seu objetivo é registrar fronteiras de
confiança, ativos e riscos para orientar revisões de segurança e a priorização de achados futuros.

Este documento consolida as políticas documentadas em [AGENTS.md](AGENTS.md), [arquitetura
§9](docs/arquitetura.md#9-governança-lgpd-e-continuidade), [contrato de
autenticação](docs/contratos/admin-auth.md) e [runbook](docs/runbook.md) como base. As descrições
abaixo diferenciam implementação observada de decisões documentadas e premissas ainda não
confirmadas.

## Sistema e componentes

Plataforma pública de indicadores turísticos agregados e relatórios para cidadãos, pesquisadores e
SMCELT. Next.js na Vercel chama FastAPI no Render; PostgreSQL e Storage privados ficam no Supabase.
O plano analítico processa dados em GitHub Actions e publica um espelho: não participa do
atendimento de requisições. Uma falha de pipeline deve preservar a última publicação.

| Componente estável | Código e responsabilidade |
|---|---|
| Portal Web | `apps/web/app/` (páginas públicas), `apps/web/components/`, `apps/web/lib/api.ts`, `apps/web/lib/exportar.ts`, `apps/web/public/sw.js`: visualização, filtros, exportação e PWA. |
| API pública | `apps/api/main.py`, `apps/api/routers/{indicadores,series,dashboard,meta,relatorios,health}.py`, serviços correspondentes: consulta anônima ao espelho e download de PDFs publicados. |
| Administração | `apps/api/{dependencies.py,services/auth.py,routers/auth.py,routers/admin.py,routers/relatorios_admin.py,services/relatorios_admin.py,schemas/auth.py,scripts/criar_usuario.py}`; `apps/web/app/admin/`, `apps/web/lib/{auth.ts,AuthContext.tsx,admin/}`: contas, sessão, autorização e recebimento de relatórios. |
| Banco de dados | `apps/api/{database.py,models/,migrations/}` e `docs/modelo-dados.md`: `app.*` transacional e `serving.*` reconstruível. |
| Storage | `apps/api/services/storage.py`, `scripts/check_infra.py`, `docs/milestones/m4-infra-supabase.md`: bucket privado `c317`, com landing, relatórios e prefixo Delta. |
| Pipeline de publicação | `data/`, `.github/workflows/pipeline.yml`: landing, dbt/DuckDB bronze→silver→gold, quarentena e publicação atômica em PostgreSQL. |
| CI/CD e hospedagem | Demais `.github/workflows/`, `render.yaml`, `apps/api/Dockerfile`, configuração Next.js e `scripts/{isolamento,relatorios}/`: builds, migrações, infraestrutura e operação. |

## Fronteiras de confiança e entradas

- **Internet → Portal/API pública:** leitores anônimos alcançam `/health`, documentação OpenAPI e
  `/api/v1/{indicadores,series,dashboard/resumo,meta/atualizacao,relatorios}` e o download por ID.
  Filtros e IDs são entradas não confiáveis. CORS limita navegadores, não autentica clientes HTTP.
- **Internet → Administração:** login público em `POST /api/v1/admin/login`; demais operações exigem
  Bearer JWT e papel `admin` ou `editor`. O recebimento multipart de PDF está implementado em `POST
  /api/v1/admin/relatorios`; arquivos e metadados de uma conta autorizada continuam entradas não
  confiáveis. O recebimento administrativo de CSV/XLSX em `/api/v1/admin/uploads` valida layouts
  e grava a landing, sem executar o plano analítico na requisição.
- **Navegador → sessão:** token e usuário ficam apenas em memória e `/admin/me` consulta o estado
  atual. Recarregar exige login. A chave legada de sessionStorage/localStorage é apagada, nunca
  recuperada. Memória também é acessível a XSS; logout não revoga uma cópia já emitida do JWT.
- **API → PostgreSQL/Storage:** credenciais de servidor dão acesso a dados e objetos privados. A
  separação `app`/`serving` é arquitetural; grants mínimos/RLS efetivos não foram verificados ao
  vivo. Não presumir isolamento por credencial só porque existem schemas separados.
- **Dados recebidos → processamento privilegiado:** CSVs em `landing/<tipo>/` entram em dbt;
  metadados/PDFs administrativos em `app.relatorio` só viram públicos quando o publisher espelha em
  `serving.relatorio`. O parser PDF roda na API antes de armazenar o arquivo.
- **GitHub/fornecedores → produção:** workflows com secrets leem Storage, processam dados, migram o
  banco e publicam; merges na main disparam deploy. PRs, dependências, Actions e contas de
  hospedagem pertencem à superfície de cadeia de suprimentos. Logs e artefatos de Actions não devem
  ser tratados como armazenamento confidencial.

## Ativos e sensibilidade

- **Segredos e contas:** hashes/senhas administrativos, JWT_SECRET, tokens de sessão, DATABASE_URL,
  SUPABASE_SERVICE_ROLE_KEY e acessos GitHub/Render/Vercel/Supabase são confidenciais e
  privilegiados.
- **Fonte transacional e histórico:** `app.usuario`, uploads, relatórios antes da publicação,
  autoria, auditoria e execuções exigem confidencialidade apropriada, integridade e recuperação. Não
  presumir que PDFs não publicados sejam públicos.
- **Estatísticas e PDFs publicados:** leitura pública intencional; arquitetura prevê dados abertos
  CC BY 4.0. O valor de segurança está na integridade, proveniência, publicação autorizada e
  disponibilidade, não no sigilo de estatísticas já publicadas.
- **Landing, backups e quarentena:** preservar originais e capacidade de reprocessamento; evitar que
  dados indevidos/credenciais apareçam em logs ou artefatos. A política proíbe dados pessoais no
  plano analítico e ingestão de FNRH/hóspedes; essa proibição não transforma um vazamento acidental
  em risco aceito. Contatos administrativos e credenciais continuam sensíveis.
- **Continuidade:** pipeline não pode derrubar o portal; `app.*` é fonte da verdade, `serving.*` é
  reconstruível. O runbook propõe backup externo criptografado e restauração isolada, mas não
  comprova execução de rotina automatizada.

## Ameaças consideradas

Premissa provisória, sem exclusões adicionais confirmadas: considerar atacante externo anônimo
(abuso de login/consulta/download), conta editor comprometida ou maliciosa (arquivo hostil,
adulteração, acesso indevido), execução de script no navegador administrativo (acesso à sessão), e
comprometimento de dependência/CI/conta de infraestrutura (segredos e publicação). Não presumir que
todo editor é um administrador de infraestrutura confiável. Acesso administrativo legítimo à
infraestrutura é uma fronteira privilegiada, não uma autorização para expor credenciais aos
leitores.

## Controles observados e limites

- Argon2, erro genérico de login e verificação de hash fictício para conta inexistente; JWT HS256
  com algoritmo, emissor, destinatário e claims obrigatórios; expiração padrão de 30 min; chave
  ausente desabilita autenticação sem derrubar leitura pública (`apps/api/services/auth.py`,
  `apps/api/dependencies.py`, `apps/api/config.py`).
- Rotas administrativas sob `Depends(exigir_editor)`; estado ativo e papel consultados no banco em
  cada requisição. `exigir_admin` existe para operações exclusivas. O login tem contadores
  atômicos no PostgreSQL, janela fixa por origem/conta e 429/Retry-After (#103).
- PDF limitado por configuração (10 MiB padrão na leitura do serviço), MIME permitido, parsing
  estrito, rejeição de PDF cifrado/sem páginas; nome de objeto aleatório, não sobrescrita, auditoria
  e compensação (`apps/api/services/relatorios_admin.py`). O middleware limita bytes antes do
  multipart, o parser tem limites de campos/arquivo e o PDF roda em worker com CPU/tempo/memória
  limitados. Isso não sanitiza conteúdo ativo; links assinados solicitam download como anexo.
- Bucket privado conforme documentação de infraestrutura; links assinados com 300 s para objetos
  referenciados em `serving.relatorio`. Estado atual das políticas do provedor não foi inspecionado.
- Publicação com transação e advisory lock; checksum; testes dbt precedem publicação; migração e
  pipeline compartilham grupo de concorrência. Erros de pipeline preservam a versão anterior
  (`data/publish/publicar.py`, workflows).
- Configuração de CORS; HTTPS exigido na documentação; secrets via ambientes. Garantias efetivas de
  TLS, grants, proteção de branch, limites de recursos e backups dependem da implantação e não foram
  verificadas nesta revisão.

## Fora de escopo e riscos aceitos documentados

- Dados pessoais de hóspedes/FNRH e funcionalidades futuras de coleta por estabelecimentos não são
  fluxos implementados desta avaliação. Código/configuração presente no repositório permanece no
  escopo do scan; ausência prevista de PII não justifica despriorizar exposição real.
- Consulta e exportação anônimas de dados já publicados são intencionais, não falhas de controle de
  acesso por si só.
- O contrato documenta ausência de refresh token e de revogação por logout: sair esquece o token no
  cliente; uma cópia emitida continua válida até expiração, desativação da conta ou rotação de
  chave. Isso não aceita roubo de token, bypass de autorização ou persistência após desativação.
- Nenhuma outra classe de atacante ou vulnerabilidade foi aceita/excluída pelos responsáveis.
  Hospedagem gratuita e dados simulados não implicam aceitar indisponibilidade, alteração de dados
  ou vazamento de segredos.

## Priorização e perguntas abertas

Ao priorizar achados, considerar tanto a probabilidade de exploração (acesso e precondições
necessários) quanto o impacto no ativo atingido. Sem uma decisão explícita sobre riscos aceitos ou
criticidade diferenciada de ativos, preservar a avaliação de severidade e explorabilidade do
scanner; premissas não confirmadas deste modelo não justificam elevar ou rebaixar achados. Usar os
nomes estáveis dos componentes acima para agrupá-los.

Questões abertas para os responsáveis: prioridade relativa de integridade pública, sigilo e
disponibilidade; eventuais atores excluídos ou riscos adicionais aceitos; confirmação de grants/RLS,
proteção de branch, limites de recursos e rotina de backups na implantação real. Até haver decisão
explícita, considerar proteção equilibrada dos ativos e todos os atores descritos, sem exclusões
adicionais.

A infraestrutura consultada está no próprio C317: Render, Actions, migrações e procedimentos
Supabase. Nenhum repositório externo de infraestrutura foi utilizado. Configurações reais não
versionadas dos provedores permanecem uma lacuna de evidência.

Revisar este modelo quando mudarem autenticação, papéis, fluxos de entrada ou publicação, dados
tratados ou infraestrutura. Registrar novas decisões de risco de forma explícita, mantendo as
perguntas não confirmadas separadas das políticas documentadas.

## Atualização #103

A limitação de login agora usa janela fixa e contadores atômicos compartilhados no PostgreSQL,
com 429/Retry-After e HMAC de conta/origem. Cabeçalhos de origem exigem peers explicitamente
confiáveis; o container não confia em proxy headers indiscriminadamente. O corpo é limitado antes
do multipart e PDFs são parseados em worker com limites de CPU/memória/tempo e páginas.
Download assinado solicita attachment; validação de PDF não equivale a sanitização.
A evidência atual e os limites implementados estão em [docs/seguranca-103.md](docs/seguranca-103.md).
Verificações de produção ainda não comprovadas foram vinculadas à #104, sem aceitação de risco.
