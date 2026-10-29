# Desenvolvimento agêntico no projeto

Como o time usa **agentes de código** neste repositório — Claude Code, Codex, Devin, Cursor,
Windsurf ou qualquer ferramenta que siga as convenções abertas. O objetivo é que qualquer pessoa
clone o projeto e tenha o mesmo contexto e as mesmas ferramentas, sem depender de qual agente
usa nem do que está configurado na máquina de quem começou.

## O que já vem no repositório

| Arquivo | Papel |
|---|---|
| `AGENTS.md` | Contexto do projeto carregado automaticamente em toda sessão: princípio de arquitetura, stack, estrutura, convenções e comandos. É o padrão aberto lido pela maioria dos agentes — e o arquivo de maior impacto, mantenha-o atualizado. |
| `.agents/skills/drawio-skill/` | Skill de diagramas (MIT, de [Agents365-ai/drawio-skill](https://github.com/Agents365-ai/drawio-skill)), versionada para o time não precisar instalar nada. |
| `.agents/skills/diagramas-c317/` | Skill do projeto: identidade visual dos diagramas e fluxo de exportação usado nos relatórios de milestone. |
| `.mcp.json` | Servidores MCP compartilhados: hoje só o do Supabase (ver abaixo). Cursor, Claude Code e outros leem esse arquivo na raiz. |

Nada mais é versionado por ferramenta: configurações específicas de cada agente (`/init`,
settings, permissões, sessões) ficam na máquina de cada um e no `.gitignore`.

## Pré-requisitos

```bash
# um agente de código — Claude Code, Codex CLI, Devin, etc.
npm install -g @anthropic-ai/claude-code   # exemplo: Claude Code
brew install --cask drawio                 # exportação de diagramas (macOS)
bash docs/setup-check.sh                   # confere o resto do ambiente
```

No VS Code, a extensão `hediet.vscode-drawio` abre os `.drawio` direto no editor.

## Como trabalhar

1. Abra o agente na raiz do repositório — o `AGENTS.md` entra em contexto sozinho.
2. Trabalhe sempre em branch (`docs/...`, `feat/...`, `fix/...`), nunca na `main`.
3. Peça o que precisa em português mesmo; a documentação do projeto é em PT-BR.
4. Antes de aceitar uma mudança estrutural, confira se ela não contraria `docs/arquitetura.md` —
   depois do Milestone III a estrutura está congelada.

## MCP do Supabase

O `.mcp.json` conecta o agente ao projeto Supabase do time (o mesmo do `DATABASE_URL`), para
consultar schemas, tabelas, logs e a documentação do Supabase sem sair da sessão.

- **Somente leitura** (`read_only=true`): o agente consulta, mas não altera nada no banco
  compartilhado. Mudança de schema continua sendo migração Alembic revisada em PR.
- O id do projeto está no próprio `.mcp.json`. Ele não é credencial: sem login numa conta
  membro da organização Supabase do time, o servidor não dá acesso a nada.
- Na primeira sessão, aprove o servidor quando o agente perguntar e faça login no Supabase pelo
  navegador (no Claude Code: `/mcp` → *supabase* → *Authenticate*). Só funciona para quem é
  membro da organização Supabase do time.

## Skills

Skills são pacotes de instruções que o agente carrega quando a tarefa combina com a descrição
delas. Ficam em `.agents/skills/` — o diretório do padrão aberto de Agent Skills — e as duas do
repositório são carregadas automaticamente, nada a instalar.

Para adicionar uma skill nova ao projeto, crie `.agents/skills/<nome>/SKILL.md` com o cabeçalho:

```markdown
---
name: <nome-em-kebab-case>
description: Use quando <situação concreta em que a skill deve disparar>.
---
```

A `description` é o que decide se a skill é carregada — descreva o **gatilho**, não a capacidade.

Só vale versionar no repositório uma skill que o time inteiro usa **neste** projeto. Skills
pessoais vão no diretório de skills da sua conta da ferramenta (`~/.claude/skills/`,
`~/.agents/skills/`, etc.).

## Boas práticas que já custaram retrabalho aqui

- **Contexto vence prompt longo**: informação estável (decisão de arquitetura, convenção, comando)
  vai para o `AGENTS.md` ou para uma skill; não para o prompt de cada sessão.
- **Um arquivo de contexto só**: tudo vive no `AGENTS.md`. Se uma ferramenta exigir outro nome
  (`GEMINI.md`, `AGENT.md`...), aponte para ele com symlink ou `@import` — nunca uma cópia.
- **Diagrama sempre exportado com `-e`** e passado pelo `repair_png.py` — o CLI do draw.io gera um
  PNG corrompido sem isso.
- **Não versionar `.venv/`**: o `apps/api/.gitignore` cuida disso, mas confira o `git status` antes
  do commit — são milhares de arquivos se escapar.
- **Revisar o que o agente escreveu antes do commit.** O trabalho é do time, e a banca vai
  perguntar o porquê de cada decisão para vocês, não para a ferramenta.
