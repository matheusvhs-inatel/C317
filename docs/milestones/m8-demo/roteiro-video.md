# Roteiro do vídeo-demo — entrega final (M8)

Demonstração da plataforma em produção para o vídeo de até **10 minutos** (cliente + disciplina).
As cenas somam **~9 min 30 s a 9 min 50 s** no bruto — se passar de 9:45, cortar a cena 8
(duplicidade, já marcada como cortável) e encurtar a cena 4.

| | |
|---|---|
| Portal | <https://c317.mth.eus> |
| Painel | <https://c317.mth.eus/admin> (acesso discreto no rodapé) |
| Repositório | <https://github.com/matheusvhs/C317> |
| Planilhas da demo | `docs/milestones/m8-demo/planilhas/` |
| PDF do boletim | `docs/milestones/m8-demo/boletim/boletim-observatorio-2026-11.pdf` |

> **Regra de ouro da gravação:** o vídeo mostra a plataforma em produção, então tudo o que
> for publicado fica visível no portal. Os dados da demo são simulados e apresentáveis
> (nomes fictícios realistas), mas façam a limpeza do pré-requisito 1 antes de gravar.

---

## 1. Pré-requisitos (na véspera ou horas antes)

- [ ] **Retirar o relatório "TESTE" de produção.** Hoje há um relatório público chamado
      literalmente "TESTE" (nº 2/2026). No painel: *Auditoria* → filtrar por *Relatórios* →
      **solicitar retirada** do item. A retirada dispara o pipeline; aguardar ~5 min e conferir
      que `/relatorios` ficou vazio. Isso cria o contraste ideal: a página começa vazia e o
      boletim aparece ao vivo no vídeo.
- [ ] **Limpar uploads antigos em revisão.** No painel, abrir *Planilhas*: se houver envios
      antigos do kit de testes (`hospedagem_valida.csv`, `fluxo_valido.csv` etc.) com status
      *Em revisão*, **excluir** cada um. Motivo: uploads pendentes entram juntos na próxima
      publicação — os dados "Teste" iriam junto para o portal. Se preferir não excluir nada,
      use `fluxo_demo_so_nov.csv` no lugar de `fluxo_demo.csv` na cena 6b (evita choque de
      períodos com o kit antigo).
- [ ] **Credenciais do painel em mãos** e login testado no dia (conta individual, papel
      admin ou editor). Senha errada mostra a mesma mensagem genérica — não entre em pânico.
- [ ] **Acordar e conferir a produção** (~10 min antes): abrir o portal, navegar em Séries,
      fazer login. O Render free dorme após 15 min sem tráfego; o health check do GitHub
      mantém acordado, mas o primeiro carregamento confirma.
- [ ] **Estado inicial esperado** (anotar para o antes/depois): dashboard mostra período de
      referência **ago/2026** nos cards mensais (leitos 905, 19 meios de hospedagem); série de
      visitantes termina em ago/2026; `/relatorios` vazio.
- [ ] **Ambiente de gravação:** abas desnecessárias fechadas, barra de favoritos oculta,
      zoom do navegador em 100% (testar 110% se a fonte ficar pequena no vídeo), Não Perturbe
      ativado, resolução de captura 1080p ou superior. Deixar uma janela do Finder aberta com
      os 4 arquivos da demo visíveis (3 CSV + 1 PDF).
- [ ] **Dois monitores ou roteiro impresso**: as falas abaixo são um guia — não ler
      literalmente, manter naturalidade.

## 2. Cenografia da edição

- Cortes limpos entre cenas; transição suave (fade de 0,3 s) só nas mudanças de ambiente
  (portal → painel → repositório).
- **O corte principal** é a espera do pipeline (cena 10 → 11): gravar até clicar em publicar,
  parar a gravação, retomar quando a execução terminar. Na edição, um cartão de texto
  "alguns minutos depois" é opcional — a execução costuma levar de 1 a 4 minutos.
- Se algo sair errado em uma cena, regravar só ela — o roteiro foi pensado em cenas
  independentes.
- Áudio: gravar em ambiente silencioso, microfone a ~20 cm, normalizar o volume na edição.

---

## 3. Roteiro cena a cena

### Cena 0 — Abertura · 0:00–0:30 · portal na home

**Tela:** página inicial do portal já carregada.

**Fala sugerida:**
> "Este é o Observatório do Turismo de Santa Rita do Sapucaí: uma plataforma web desenvolvida
> em parceria com a Secretaria Municipal de Turismo. Hoje os dados do turismo do município
> ficam em planilhas internas, sem acesso público — e o histórico se perde. A plataforma
> resolve os dois lados: o cidadão consulta indicadores e relatórios, e a secretaria publica
> dados novos sem depender de nenhum programador."

### Cena 1 — Portal: painel de indicadores (UC01) · 0:30–1:15

**Ações:** mostrar os 6 cards de resumo; apontar variação percentual com seta; rolar até o
gráfico de evolução; destacar **fonte** e **última atualização** visíveis em cada gráfico.

**Fala:**
> "A página inicial traz o painel com os seis indicadores centrais: empregos e empresas do
> turismo, fluxo de visitantes, leitos, meios de hospedagem e ocupação média. Cada card mostra
> o valor mais recente e a variação em relação ao período anterior. Tudo indica a fonte e a
> data de atualização — transparência sobre a procedência do dado."

> **Edição:** este é o "antes". Guardar este trecho para comparação com a cena 12.

### Cena 2 — Séries históricas e filtros (UC02) · 1:15–2:15

**Ações:** menu *Séries* → escolher *Fluxo de visitantes* (ou *Taxa de ocupação hoteleira*);
mover os filtros de período; trocar para *Empregos formais no turismo* e mostrar o filtro de
**setor** (hospedagem, alimentação, cultura e lazer…); **copiar a URL e abrir em aba nova**
mostrando o mesmo recorte; filtrar período sem dados (ex.: 2010) para mostrar a mensagem
explicativa com opção de limpar filtros; voltar.

**Fala:**
> "Em Séries históricas, cada indicador pode ser filtrado por período — e os indicadores
> econômicos também por setor do turismo: hospedagem, alimentação, transporte. O recorte
> fica gravado na própria URL — copiar o link e abrir em outra aba traz exatamente a mesma
> visão, o que facilita compartilhar uma análise. Se o filtro não tem dados, o portal explica
> em vez de mostrar um gráfico vazio quebrado."

### Cena 3 — Exportação de dados (UC03) · 2:15–2:45

**Ações:** no gráfico, baixar em **CSV** e abrir o arquivo (editor de texto ou Excel);
mencionar o JSON.

**Fala:**
> "Os dados do recorte podem ser exportados em CSV — já formatado para o Excel brasileiro —
> ou em JSON para uso técnico, sempre com fonte, data de atualização e a licença aberta
> Creative Commons."

### Cena 4 — Relatórios e institucional (UC04/UC05) · 2:45–3:05

**Ações:** abrir *Relatórios* — mostrar a página **vazia** (é o esperado agora); passar
rapidamente por *Metodologia e fontes*.

**Fala:**
> "A página de relatórios ainda está vazia — daqui a pouco ela ganha um boletim publicado ao
> vivo. A metodologia de cada indicador é pública, com a classificação de atividades do
> turismo usada nos cálculos."

### Cena 5 — Acesso ao painel (UC06) · 3:05–3:35

**Ações:** rolar ao rodapé → link discreto de acesso administrativo → login com e-mail e
senha → mostrar saudação com nome, papel (editor/administrador) e validade da sessão.

**Fala:**
> "Para a secretaria, o acesso administrativo fica discreto no rodapé. O login é individual,
> com senha protegida por hash moderno e sessão com expiração — cada publicação fica
> associada a uma pessoa, como veremos na auditoria."

### Cena 6 — Upload e validação de planilha (UC07/UC12) · 3:35–4:35

**Ações:** *Planilhas* → tipo **Hospedagem** → enviar `hospedagem_demo.csv` →
feedback: **57 aceitas · 0 rejeitadas** → abrir *Ver validação* rapidamente.

**Fala:**
> "A secretaria recebe as planilhas dos estabelecimentos e envia aqui mesmo. Vou enviar o
> fechamento de hospedagem de setembro a novembro: 19 estabelecimentos, 57 linhas. A validação
> acontece na hora, no envio — não semanas depois num e-mail."

**6b (rápido, ~15 s):** tipo **Fluxo de visitantes** → enviar `fluxo_demo.csv` →
**3 aceitas · 0 rejeitadas**.

> "O mesmo para o fluxo de visitantes do trimestre."

### Cena 7 — Validação com erros (o momento "uau" da qualidade) · 4:35–5:15

**Ações:** tipo **Hospedagem** → enviar `hospedagem_demo_erros.csv` →
feedback: **1 aceita · 5 rejeitadas** → abrir *Ver validação* e ler 2-3 motivos
(linha 3 período inválido, linha 4 CNPJ, linha 7 ocupação acima de 100%).

**Fala:**
> "E quando a planilha vem com problema? Enviei uma propositalmente errada: uma linha válida
> foi aceita e cinco rejeitadas, cada uma com o número da linha e o motivo — mês treze,
> CNPJ incompleto, ocupação acima de cem por cento. A linha boa entra, as ruins ficam de fora.
> É a mesma regra que o pipeline aplica depois: o gestor corrige na origem."

### Cena 8 — Proteção contra duplicidade · 5:15–5:30 · *(cortável se faltar tempo)*

**Ações:** reenviar `hospedagem_demo.csv` → erro **409 — planilha já enviada**.

**Fala:**
> "Se a mesma planilha for enviada de novo, o sistema reconhece pelo conteúdo e impede a
> duplicidade."

### Cena 9 — Relatório em PDF (UC08) · 5:30–6:10

**Ações:** *Relatórios* → preencher: **Número** `12`, **Ano** `2026`,
**Título** `Boletim mensal — novembro de 2026`, **Resumo** (uma frase, livre),
**Temas** `hospedagem, fluxo de visitantes, emprego` → anexar
`boletim-observatorio-2026-11.pdf` → *Enviar relatório para publicação*.

**Fala:**
> "Além de dados brutos, o Observatório publica relatórios em PDF — os boletins mensais.
> Número, ano, título e temas para filtro, e o arquivo validado no envio."

### Cena 10 — Publicação (UC10) · 6:10–6:40

**Ações:** voltar em *Planilhas* → no upload *Em revisão*, clicar em **Publicar** →
*Confirmar publicação* → ir para *Execuções* → mostrar a execução `enfileirado` /
`em execução`.

**Fala:**
> "Nada disso está no ar ainda: enviar só deixa o conteúdo em revisão. A decisão de publicar
> é explícita. Ao confirmar, a plataforma dispara o pipeline de dados: ele valida tudo de novo,
> recalcula os indicadores e troca a versão pública numa única transação — se qualquer etapa
> falhar, o portal continua com a versão anterior, íntegra. Vamos acompanhar a execução."

**⟶ PARAR A GRAVAÇÃO. Retomar quando o status for `sucesso` (1–4 min; atualizar a página).**

### Cena 11 — Execução concluída (UC11) · 6:40–6:55

**Ações:** *Execuções* com status **sucesso**, horário de início/fim.

**Fala:**
> "Execução concluída com sucesso. Cada ciclo fica registrado com status e horário — a
> secretaria acompanha sem precisar falar com desenvolvedor."

### Cena 12 — Portal atualizado (o momento-chave) · 6:55–7:55

**Ações:** voltar ao portal público e **recarregar**:
cards agora com **nov/2026** — leitos ~864, ~20 meios de hospedagem, ocupação ~70% →
*Séries* → *Fluxo de visitantes*: série estendida até novembro → abrir o link copiado
em aba nova (recorte persistente com os dados novos).

**Fala:**
> "De volta ao portal público, sem nenhum deploy, sem nenhum programador: os cards agora
> mostram novembro de 2026 — a ocupação média subiu para cerca de 70% com a temporada de
> feriados. A série de visitantes ganhou os três meses novos. Foi a secretaria quem publicou,
> minutos atrás, pelo painel."

> **Edição:** ótimo ponto para um split screen ou corte seco "antes/depois" usando a cena 1.

### Cena 13 — Relatório público e download (UC04/UC05 completo) · 7:55–8:30

**Ações:** *Relatórios* → o **Boletim nº 12** aparece → filtrar por tema/ano rapidinho →
clicar no download → o PDF abre/baixa → mostrar o boletim na tela.

**Fala:**
> "E o boletim enviado antes da publicação já está no ar: número, ano, temas para filtro.
> O download passa pela API, que entrega o arquivo com link seguro e temporário do
> armazenamento — o PDF original nunca é exposto diretamente."

### Cena 14 — Auditoria (UC13) · 8:30–9:00

**Ações:** painel → *Auditoria* → mostrar a trilha: **recebeu** (uploads), **solicitou
publicação**, **publicou**, com autor, data e hora.

**Fala:**
> "Tudo o que aconteceu fica na trilha de auditoria: quem recebeu cada arquivo, quem solicitou
> e quando a publicação aconteceu. É a prestação de contas embutida no sistema — essencial
> para um órgão público, e o histórico não se perde mais entre gestões."

### Cena 15 — Repositório e como executar · 9:00–10:00

**Tela:** repositório no GitHub (`github.com/matheusvhs/C317`) — mostrar README, depois
colocar os comandos na tela (terminal ou overlay de texto na edição — bloco no apêndice).

**Fala:**
> "O projeto é inteiramente open source, com licenças que permitem à Prefeitura operar sem
> custo recorrente. Para executar em outra máquina são necessárias quatro ferramentas:
> **Git, Python 3.12 ou 3.13, Node.js e Docker** — ou um PostgreSQL local no lugar do Docker.
> Depois de clonar, o script `docs/setup-check.sh` verifica o ambiente. São três componentes:
> primeiro o **pipeline de dados**, em dbt, que monta os indicadores de exemplo; depois a
> **API**, em FastAPI, com as migrações aplicadas pelo Alembic — e uma execução do publicador
> que carrega os indicadores no espelho de leitura; e por fim o **portal**, em Next.js,
> apontado para a API local. Os comandos exatos estão no README e na documentação do
> repositório, incluindo o runbook de operação escrito para a secretaria. Obrigado."

---

## 4. Apêndice — bloco de comandos para a cena 15

Mostrar na tela (terminal real ou overlay de texto na edição). São os comandos documentados
em `README.md`, `data/README.md` e `AGENTS.md`:

```bash
# Ferramentas: Git · Python 3.12/3.13 · Node.js · Docker (ou PostgreSQL 17 local)
git clone https://github.com/matheusvhs/C317.git && cd C317
bash docs/setup-check.sh          # confere o ambiente

# 1) Pipeline de dados (dbt + DuckDB — monta os indicadores de exemplo)
cd data
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
DBT_PROFILES_DIR=. .venv/bin/dbt build --vars '{landing_path: mock/landing}'

# 2) API (FastAPI + PostgreSQL + Alembic)
cd apps/api
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env              # preencher DATABASE_URL e JWT_SECRET
.venv/bin/alembic upgrade head    # cria os schemas app e serving no banco
.venv/bin/uvicorn main:app --reload      # http://127.0.0.1:8000/docs

# 3) Publicar os indicadores no espelho de leitura (após o passo 2)
cd data
DATABASE_URL=postgresql://... .venv/bin/python publish/publicar.py --duckdb target/observatorio.duckdb

# 4) Portal (Next.js)
cd apps/web
npm ci
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run dev   # http://127.0.0.1:3000
```

## 5. Contingências

| Situação | O que fazer |
|---|---|
| Primeira carga do portal lenta | Render free acordando (~20–50 s). Aguardar fora da gravação; o health check costuma manter acordado |
| Execução falha | Conferir o motivo em *Execuções*. O portal continua com a versão anterior (é o comportamento projetado). Regravar da cena 10 em diante após corrigir |
| Upload rejeitado inesperadamente | Não improvisar edição do CSV ao vivo; parar, verificar o motivo na validação, regravar a cena |
| Produção fora do ar no dia | Último recurso: sandbox local (`testes/README.md` parte 3) cobre login/uploads/validação, mas **sem** dados públicos — o vídeo perde o ato 1 e o antes/depois |
| Nervosismo na senha | Errar a senha mostra mensagem genérica e conta no limite de tentativas; testar o login 10 min antes |

## 6. Números de referência para o pós-publicação (conferência)

Após o `sucesso` da execução, o esperado é:

- Cards mensais com período de referência **nov/2026**; leitos ≈ **864**,
  meios de hospedagem ≈ **20**, ocupação média ≈ **70%** (setas de variação contra ago/2026);
- *Fluxo de visitantes* com pontos em set (10.315), out (11.872) e nov/2026 (12.480);
- `/relatorios` com o **Boletim nº 12/2026**;
- *Auditoria* com os eventos da sessão de gravação, assinados pela conta usada;
- `GET /api/v1/meta/atualizacao` com versão nova (visível no rodapé/fonte dos gráficos).
