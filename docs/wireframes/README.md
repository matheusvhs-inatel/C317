# Wireframes — portal público e painel administrativo

Entrega da issue #16 (M4) e insumo direto do M5 (front público) e do M6 (painel admin).

- **Fonte editável:** [Figma — Observatório do Turismo SRS](https://www.figma.com/design/xoP4VFD4YihH4lSUBI2tDl/Sem-t%C3%ADtulo?node-id=0-1&t=dHBI7zjXLQpzucwV-1)
- **Cópias versionadas:** as imagens desta pasta (exportadas das telas do Figma). Se o Figma e as
  imagens divergirem, vale o Figma; atualize as imagens na mesma alteração.

## Telas

Arquivo
Tela
Casos de uso
Endpoints da API

`01_home_desktop.png` · `02_home_mobile.png`
Home/dashboard do portal
UC01, UC03
`GET /dashboard/resumo`, `GET /series`, `GET /relatorios`, `GET /meta/atualizacao`

`03_series_desktop.png` · `04_series_mobile.png`
Séries históricas com filtros
UC02, UC03
`GET /indicadores`, `GET /series`, `GET /meta/atualizacao`

`05_relatorios_desktop.png` · `06_relatorios_mobile.png`
Relatórios com filtro e download
UC04, UC05
`GET /relatorios`, `GET /relatorios/{id}/download`

`07_login_mobile.png`
Login do painel
UC06
autenticação JWT (rota de login a definir na API)

`08_uploads_desktop.png`
Uploads e publicação
UC07, UC08, UC10
`POST /admin/uploads`, `POST /admin/uploads/{id}/publicar`

`09_modal_publicacao_desktop.png`
Confirmação de publicação de dados
UC10
`POST /admin/uploads/{id}/publicar`

`10_execucoes_desktop.png`
Execuções do pipeline
UC11
`GET /admin/execucoes`

## Regras que as telas seguem

- Identidade visual: gradiente `#0A4AAD → #6C5CE0 → #C750D6` no cabeçalho do portal.
- Todo gráfico mostra **fonte** e **última atualização** (`/meta/atualizacao`).
- Front genérico por indicador: o indicador vem do catálogo `/indicadores`, sem tela específica.
- Rodapé do portal com licença CC BY 4.0 e links de metodologia e sobre.
- Estados de carregando, vazio e erro previstos (ver séries e relatórios).
- Status de upload: `rascunho`, `em_revisao`, `publicado`, `rejeitado`. Status de execução:
  `enfileirado`, `executando`, `sucesso`, `falha` (conforme `docs/modelo-dados.md`).
- Fora do escopo desta entrega: fase 2 (coleta pelos estabelecimentos, inventário turístico e
  validação de submissões).

## Limitações conhecidas

Os wireframes são ilustrativos; nomes, números e datas são placeholders. 
