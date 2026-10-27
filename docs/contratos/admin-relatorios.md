# Formulário de relatórios — #35

Integrado à sessão do painel (#28/#29) e ao backend já entregue em
[`admin-relatorios-api.md`](./admin-relatorios-api.md), que é o contrato
autoritativo do endpoint. Não cria rotas públicas de escrita nem gravação direta
em `serving`.

## Telas

- `app/admin/(painel)/relatorios/page.tsx` monta `PublicarRelatorio` com o
  adaptador `criarRelatoriosAdminApi(buscarAdmin)` criado por `useMemo`. O token
  nunca é lido nem guardado no front da página — quem assina a requisição é
  `AuthContext.buscarAdmin`, que encerra a sessão ao receber 401.
- `PainelShell` ganhou navegação entre seções (`Início` → `/admin`,
  `Relatórios` → `/admin/relatorios`) e a home do painel tem um card funcional
  "Relatórios em PDF" que abre a página. Os demais cards seguem "Em breve".

## Contrato efetivo

`POST /api/v1/admin/relatorios`, `Authorization: Bearer <JWT>`, multipart —
campos, limites e códigos conforme `admin-relatorios-api.md`. Resposta `201`
com `{id: number}` confirma o **recebimento**, não a publicação: o relatório só
aparece no portal depois que o pipeline espelha `app.relatorio` em
`serving.relatorio` na próxima versão publicada.

## Comportamento do formulário

- Valida no cliente antes de chamar a API: número inteiro 1–2147483647, ano
  1900–2100, título obrigatório até 250 caracteres, resumo até 5000, até 20 temas
  (80 caracteres cada, duplicados ignorando caixa são removidos mantendo o
  primeiro) e arquivo `.pdf` não vazio. Falhas locais focam o alerta.
- Bloqueia reenvio enquanto a requisição está em curso (fieldset desabilitado).
- Em erro recuperável (409/413/415/422/502/503), campos e arquivo selecionado são
  preservados; a mensagem específica vem do mapeamento de `ApiError` no adaptador.
- Em 401 a sessão é encerrada pelo `AuthContext` e a guarda leva ao login — por
  segurança o formulário é descartado junto; em 403 só a mensagem de permissão
  aparece e a sessão continua.
- Sucesso limpa o formulário e avisa "recebido, aguarde a publicação pelo
  pipeline", com link para a listagem pública `/relatorios`.

## Verificação

Cobertura E2E em navegador real contra a API real (SQLite em memória + Storage
stub): ver `docs/evidencias/admin-35/README.md` e
`apps/web/scripts/testar-formulario-relatorios.mjs`.
