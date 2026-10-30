-- privilegios.sql — cria as credenciais de menor privilégio da plataforma.
--
-- Separa o acesso ao banco em dois papéis, encerrando o uso da mesma credencial
-- privilegiada pela API e pelo publisher (achado da auditoria #104/#109):
--   api_app    → lê serving.*; lê/escreve apenas as tabelas app que o runtime usa.
--   publisher  → escreve serving.*; escreve apenas acompanhamento em app
--                (upload, execucao_pipeline, auditoria, relatorio).
-- Nenhum dos dois é superuser, dono de objeto ou BYPASSRLS.
--
-- Uso (operador, uma vez por ambiente — nunca versionar as senhas):
--   psql "$DATABASE_URL_ADMIN" \
--     -v senha_api='...' -v senha_publisher='...' \
--     -f scripts/privilegios.sql
--
-- A senha pode ser trocada depois sem refazer os grants:
--   ALTER ROLE api_app WITH PASSWORD '...';
--
-- Tabelas novas criadas por migrações futuras NÃO herdam grants — rode o trecho
-- de GRANT correspondente novamente (as DEFAULT PRIVILEGES abaixo cobrem tabelas
-- criadas pelo papel 'postgres', dono atual dos schemas).

\set ON_ERROR_STOP on

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'api_app') THEN
    CREATE ROLE api_app LOGIN;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'publisher') THEN
    CREATE ROLE publisher LOGIN;
  END IF;
END
$$;

ALTER ROLE api_app WITH PASSWORD :'06ca62e5dff7b0250d631ca0465bd384daa90d857959c620';
ALTER ROLE publisher WITH PASSWORD :'4256e53a4fc3622dd3ef882c09208b308a34384339b85aaa';

ALTER ROLE api_app NOBYPASSRLS;
ALTER ROLE publisher NOBYPASSRLS;

-- ---------------------------------------------------------------- api_app --
GRANT USAGE ON SCHEMA app, serving TO api_app;

-- leitura do espelho publicado (contrato público e admin)
GRANT SELECT ON ALL TABLES IN SCHEMA serving TO api_app;

-- autenticação (somente leitura; criação de usuário é script do operador)
GRANT SELECT ON app.usuario TO api_app;

-- runtime administrativo da API
GRANT SELECT, INSERT, UPDATE, DELETE ON app.upload          TO api_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON app.relatorio       TO api_app;
GRANT SELECT, INSERT              ON app.auditoria          TO api_app;
GRANT SELECT, INSERT, UPDATE      ON app.execucao_pipeline  TO api_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON app.login_limits    TO api_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA app     TO api_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA serving TO api_app;

-- ------------------------------------------------------------- publisher --
GRANT USAGE ON SCHEMA app, serving TO publisher;

-- serving é reconstruível: o publisher refaz o conteúdo a cada publicação
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA serving TO publisher;

-- acompanhamento transacional do pipeline
GRANT SELECT, UPDATE              ON app.upload           TO publisher;
GRANT SELECT, INSERT, UPDATE      ON app.execucao_pipeline TO publisher;
GRANT SELECT, INSERT              ON app.auditoria        TO publisher;
GRANT SELECT                      ON app.usuario          TO publisher;
GRANT SELECT                      ON app.relatorio        TO publisher;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA app     TO publisher;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA serving TO publisher;

-- ---------------------------- default privileges (futuras tabelas) --------
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA serving
  GRANT SELECT ON TABLES TO api_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA serving
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO publisher;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA app
  GRANT SELECT ON TABLES TO api_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA app
  GRANT SELECT ON TABLES TO publisher;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA app
  GRANT USAGE, SELECT ON SEQUENCES TO api_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA app
  GRANT USAGE, SELECT ON SEQUENCES TO publisher;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA serving
  GRANT USAGE, SELECT ON SEQUENCES TO api_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA serving
  GRANT USAGE, SELECT ON SEQUENCES TO publisher;
