# Controles e evidências — #103

## Login

A migração `0003_login_limits` cria somente `app.login_limits`, sem tocar em serving.
Os contadores usam upsert atômico no PostgreSQL e são compartilhados por processos/instâncias.
A janela fixa começa na primeira tentativa: 900 s, 30 tentativas por origem e 10 por conta.
Todos os logins contam antes do Argon2, independentemente de a conta existir; não há consulta
prévia de existência. 429 devolve mensagem genérica e Retry-After em segundos. Tentativas
bloqueadas não renovam a janela. Não há estado de bloqueio permanente. Ataques continuados
podem consumir novas janelas: monitoramento e resposta do operador continuam necessários.

Chaves HMAC com JWT_SECRET evitam guardar e-mails/IPs em claro. Contadores saturam no limite+1,
e entradas vencidas são removidas no próximo login. O limite por origem é aplicado antes do
limite por conta, limitando a criação de chaves por origem. Falha de armazenamento retorna 503,
sem liberar tentativas ilimitadas. O portal público continua disponível.

`LOGIN_WINDOW_SECONDS`, `LOGIN_ORIGIN_LIMIT`, `LOGIN_ACCOUNT_LIMIT` parametrizam a política.
Aplicar migração antes de implantar a API. A revisão `0004` une `0003` (status de
execução) e `0003_login_limits`: `alembic upgrade head` aplica os dois ramos sem
reescrever migrações já publicadas.

O container usa `--no-proxy-headers`. `LOGIN_TRUSTED_PROXIES=[]` ignora X-Forwarded-For;
com CIDRs explícitos, a cadeia é percorrida da direita para a esquerda até o primeiro peer
não confiável. Cabeçalhos inválidos/duplicados são ignorados. Não usar redes universais.
No Render, peers e contrato de headers precisam de comprovação pelo operador (#104).
Até lá, o limite por origem agrega o peer direto, podendo incluir vários clientes.

## Sessão

Token e usuário ficam apenas em memória do módulo/contexto React. Recarregar ou abrir outra
aba exige login. A versão nova apaga a chave legada dos armazenamentos sem recuperá-la.
Expiração, logout e 401 limpam a sessão; 403 preserva a sessão. A API continua consultando
papel/ativo no banco. Memória não elimina XSS; logout não revoga um JWT copiado.

## Upload e PDF

Antes do parser multipart, o middleware conta bytes reais do corpo, inclusive sem
Content-Length ou com tamanho falso. Máximo: limite do arquivo + 64 KiB para o envelope;
login tem 8 KiB. Corpos comprimidos não são aceitos. O recebimento tem timeout total de 15 s
e spool em disco acima de 1 MiB. Depois, multipart aceita um arquivo, até oito campos e
16 KiB por campo. Os limites por arquivo continuam valendo e não são substituídos pelo envelope.

O PDF é validado em subprocesso descartável: timeout de parede 5 s, CPU 2 s, até 2000 páginas,
limite de espaço de endereços 256 MiB no Linux e no máximo um parser simultâneo por processo.
A espera pela vaga é de até 5 s; indisponibilidade retorna 503. O Uvicorn limita a oito
conexões/tarefas concorrentes por processo; limites maiores de arquivo exigem rever a capacidade.
MIME, parsing estrito e rejeição de arquivos cifrados/sem páginas são preservados. O worker
não imprime conteúdo ou detalhes do parser. Bucket privado, nomes aleatórios, não sobrescrita,
auditoria e compensação continuam no fluxo anterior.

Isso **não sanitiza PDF**: JavaScript/ações embutidas podem existir em um documento válido.
O link assinado solicita download por `download=relatorio.pdf`, evitando a abertura inline
por padrão. Quem baixar pode abrir conteúdo ativo num leitor local. Comprovar o header efetivo
Content-Disposition no Storage de produção é pendência da #104; não alegar garantia sem teste.
Referência: https://supabase.com/docs/guides/storage/serving/downloads

## Evidência e operação

Testes isolados usam SQLite/PostgreSQL descartável, relógio controlado e arquivos em memória.
`test_seguranca.py`, `test_auth.py` e `test_publicacao_relatorios.py` cobrem limites, janela,
origem falsificada, compartilhamento/concorrência, multipart e parser. O E2E de sessão usa API
real com banco isolado e confirma 401/403, logout, reload, expiração e ausência de persistência.

A consulta GitHub à proteção clássica da main retornou HTTP 404 em 29/10/2026. Isso não comprova
falta de proteção: rulesets e permissões precisam ser examinados pelo operador.
Não foram consultadas credenciais nem alterados grants, policies, backups ou segredos de produção.
O script `scripts/auditar_seguranca.py` é somente leitura e imprime capacidades/TLS, nunca DSNs.
Ele foi exercitado apenas contra o banco descartável; isso não comprova os privilégios de produção.
Privilégios/RLS/Data API, bucket, TLS efetivo, logs/artefatos, proxies, proteção e ensaio de
restauração permanecem na issue #104, com responsável e prazo. Não são controles comprovados
nem riscos aceitos. Não houve publicação no ambiente compartilhado.

### Resultado desta entrega

191 testes da API passaram com PostgreSQL descartável. Os 34 testes focados de segurança/PDF
passaram, assim como Ruff, OpenAPI, tipos e build. O E2E de sessão verificou seis condições e o
E2E de relatórios atualizado passou em 18 verificações. Os quatro jobs técnicos do CI passaram.
O preview Vercel está bloqueado porque o autor dos commits não tem acesso à equipe do projeto;
essa dependência operacional está na #104 e não é erro do build local.

### Credenciais separadas (#109)

A auditoria da #104 confirmou a lacuna já registrada acima: API e publisher usavam a
mesma credencial `postgres`, com bypass de RLS e DML total nos dois schemas.
`scripts/privilegios.sql` cria `api_app` e `publisher` com grants mínimos e
`NOBYPASSRLS`; `apps/api/tests/test_privilegios.py` prova os grants no banco
descartável do CI. A ativação em produção é passo do operador (runbook): executar o
script, atualizar `DATABASE_URL` do Render e do secret do Actions e re-auditar.
