# Kit de teste manual — Observatório do Turismo de SRS

Arquivos prontos para exercitar a plataforma de ponta a ponta: portal público, painel do
gestor, validação de planilhas, pipeline de publicação e trilha de auditoria.

| Arquivo | Tipo no painel | Resultado esperado no envio |
|---|---|---|
| `planilhas/hospedagem_valida.csv` | Hospedagem | **4 aceitas, 0 rejeitadas** |
| `planilhas/hospedagem_com_erros.csv` | Hospedagem | **1 aceita, 5 rejeitadas** (ver motivos abaixo) |
| `planilhas/fluxo_valido.csv` | Fluxo de visitantes | **2 aceitas, 0 rejeitadas** |
| `planilhas/emprego_valido.csv` | Emprego | **3 aceitas, 0 rejeitadas** |
| `planilhas/empresas_valida.csv` | Empresas | **3 aceitas, 0 rejeitadas** |
| `relatorio-teste.pdf` | — | PDF válido de 1 página para o formulário de relatórios |

Os arquivos de erro foram conferidos contra o validador real (`apps/api/services/planilhas.py`).
As rejeições esperadas de `hospedagem_com_erros.csv` são:

- linha 3 — `periodo inválido: "2026-13"`
- linha 4 — `cnpj inválido: "123"`
- linha 5 — `leitos vazio ou ausente`
- linha 6 — `ocupacao_pct inválido: "120"`
- linha 7 — `ocupacao_pct inválido: "abc"`

> **Atenção, produção.** Enviar planilha só a deixa `em_revisao` — sem efeito público.
> **Publicar** dispara o pipeline de verdade (GitHub Actions, alguns minutos) e **altera o
> que o portal mostra**. As planilhas usam os períodos 2026-09 a 2026-11 e nomes
> "…Teste…" justamente para serem fáceis de reconhecer no portal. Os dados atuais são todos
> simulados, então um teste de publicação não estraga nada — mas se preferir não tocar em
> produção, faça tudo na **Parte 3 (sandbox local)**.

---

## Parte 1 — Portal público (sem login, ~5 min)

Em <https://observatorio-turismo-srs.vercel.app>:

1. **Painel** — a página inicial mostra os 6 cards de resumo (empregos, empresas,
   visitantes, leitos, meios de hospedagem, ocupação) e o gráfico de evolução. Cada gráfico
   exibe **fonte** e **última atualização** — hoje a fonte diz "Dados simulados para
   demonstração", o que é o esperado.
2. **Séries históricas** — escolha um indicador (ex.: *Taxa de ocupação hoteleira*) e
   filtre por período. A URL muda com os filtros: copie e abra em outra aba — o mesmo
   recorte deve aparecer. Filtre um período sem dados (ex.: 2010) e confira a mensagem de
   "sem publicação para o filtro", em vez de gráfico em branco.
3. **Exportar** — no gráfico, baixe em **CSV** e em **JSON** e abra os arquivos.
4. **Relatórios** — a página existe e hoje deve estar vazia (nenhum relatório publicado
   ainda). Depois do passo 7 da Parte 2, o `relatorio-teste.pdf` aparece aqui.
5. **Metodologia** e **Sobre** — páginas institucionais.
6. *(Opcional)* **PWA** — no Chrome, o app é instalável e tem página de *offline*.

Saúde da API direto no navegador:
<https://observatorio-turismo-api.onrender.com/health> → `{"status":"ok"}` e
<https://observatorio-turismo-api.onrender.com/docs> → contrato OpenAPI.

## Parte 2 — Painel do gestor (produção)

Pré-requisito: uma conta em `app.usuario` (criação: `docs/contratos/admin-auth.md`). Se não
tiver credencial, pule para a Parte 3.

1. **Login** — <https://observatorio-turismo-srs.vercel.app/admin/login>. Entre e confira a
   saudação com seu nome, papel e validade da sessão. Tente uma senha errada antes: a
   mensagem é a mesma ("E-mail ou senha inválidos") — não revela se a conta existe.
2. **Upload válido** — em *Planilhas e publicação*, tipo **Hospedagem**, envie
   `hospedagem_valida.csv`. Esperado: **4 aceitas · 0 rejeitadas** e o upload na lista com
   status *em revisão*.
3. **Upload com erros** — envie `hospedagem_com_erros.csv`. Esperado: **1 aceita · 5
   rejeitadas**. Abra o detalhe do upload: as 5 linhas aparecem com o número e o motivo — o
   mesmo que teriam na quarentena do pipeline.
4. **Duplicidade** — envie `hospedagem_valida.csv` de novo. Esperado: **409 — planilha já
   enviada**.
5. **Demais tipos** — repita com `fluxo_valido.csv`, `emprego_valido.csv` e
   `empresas_valida.csv` nos tipos correspondentes (emprego/empresas são **anuais**:
   período `2025`).
6. **Publicar** *(altera o portal — ver aviso no topo)* — no upload *em revisão*, clique em
   publicar. Em *Execuções do pipeline* a execução aparece como `enfileirado` e avança para
   `em_execução`/`sucesso` (ou `falha`, com o motivo). Quando terminar,
   `GET /api/v1/meta/atualizacao` mostra uma versão nova e os indicadores de hospedagem
   passam a incluir set/out/2026.
7. **Relatório em PDF** — em *Relatórios em PDF*, preencha: Número `99`, Ano `2026`,
   Título "Boletim de teste", Temas `teste, demonstração` (separados por vírgula) e anexe
   `relatorio-teste.pdf`. O relatório **só fica público após a próxima execução do
   pipeline** (a que você disparou no passo 6, ou o cron a cada ~30 min). Aí ele aparece em
   */relatorios* e o botão de download redireciona para uma URL assinada do Storage.
8. **Auditoria** — em *Auditoria*, veja os eventos de quem recebeu e publicou cada arquivo,
   com data e hora (UC13).
9. **Guarda de rota** — saia (ou abra anônima) e tente `/admin` direto: deve voltar ao
   login.

## Parte 3 — Sandbox local (não toca em produção)

Roda a API real com SQLite em memória + stubs de Storage/GitHub. Ideal para testar o painel
sem credencial nem efeito público.

```bash
# terminal 1 — API de teste (porta 8123)
cd apps/web/scripts
../../api/.venv/bin/python api_teste.py --porta 8123 --cors http://127.0.0.1:3000

# terminal 2 — front apontado para o sandbox
cd apps/web
NEXT_PUBLIC_API_URL=http://127.0.0.1:8123 npm run dev
```

- Login do sandbox: `editor.e2e@example.org` / `senha-do-e2e-local`.
- Repita os passos 2–4 da Parte 2: uploads, rejeições e 409 funcionam igual.
- `GET http://127.0.0.1:8123/_teste/gravados` lista o que o Storage "receberia".
- `GET /_teste/identidade` responde `c317-relatorios-e2e` — confirme antes de testar para
  não confundir sandbox com produção.

Limitações do sandbox (por desenho):

- **Publicar falha de propósito** (`DispatchError` no disparo do GitHub) — exercita o
  fluxo alternativo A3 do UC10: o upload fica `em_revisao` para o próximo ciclo.
- **Sessão só em memória**: F5 desloga.
- **Banco em memória**: reiniciar a API zera uploads, relatórios e execuções. As páginas
  públicas ficam sem dados (o serving não existe no sandbox).
- Relatório enviado vai para a lista do Storage stub, não para um bucket.

## O que este kit não cobre

- **UC09/UC14 (fase 2)** — formulário de ocupação do estabelecimento por token e a fila de
  validação: ainda não existem (issues #38/#39).
- **Teste de carga** nas rotas públicas — issue #43.
- Dados reais da SMCELT — ainda não chegaram; entram pela mesma landing destas planilhas.
