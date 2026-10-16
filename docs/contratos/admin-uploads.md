# Integração da tela de uploads — #31 (draft)

`Uploads` está pronto para receber o adaptador autenticado do painel. Não cria rota pública
ou implementação paralela de login. A montagem na rota protegida depende de #28, #29 e #30;
o botão de publicação depende de #32. Esta PR não conclui o fluxo ponta a ponta.

Exemplo de montagem dentro do layout autenticado da #29, com adaptador estável (useMemo):

```tsx
const api = useMemo(() => criarUploadsApi(() => token), [token]);
return <Uploads api={api} />;
```

`token` vem da sessão do painel. Não há leitura de localStorage, persistência de JWT ou
uso de chaves Supabase no componente. O adaptador envia Authorization Bearer e não faz
requisições sem token. A autorização definitiva é responsabilidade da API da #28.

## Contrato proposto para confirmar com #30/#32

- `GET /api/v1/admin/uploads` → array de `Upload` (tipo exportado no componente).
- `POST /api/v1/admin/uploads` → multipart `tipo_dado` e `arquivo`; resposta `Upload` com
  contagens e `rejeicoes: [{linha, motivo}]`. Cabeçalho CSV conta como linha 1.
- `POST /api/v1/admin/uploads/{id}/publicar` → qualquer resposta 2xx aceita o pedido. A tela
  avisa que o portal só muda depois do pipeline; não inventa status `publicado`.
- 401/403: renovar login; 409: duplicado/conflito; 413: tamanho; 422: formato inválido.

As respostas ainda não estão no OpenAPI. Ajustar o adaptador após o backend definir o
contrato final. O tipo do upload respeita os quatro estados e os campos do modelo de dados.

Modelos CSV em `public/modelos/` têm somente os cabeçalhos do layout oficial, separados por
ponto e vírgula; não inserem dados fictícios como se fossem informações oficiais.

## Cobertura da interface

Seleção de tipo e CSV/XLSX, modelos por tipo, contagem de aceitas/rejeitadas, tabela de motivos,
lista com status, confirmação da publicação para `em_revisao`, recuperação de erro e proteção
contra duplo clique durante envio/publicação. Somente o servidor valida o conteúdo da planilha.

Não mergear como tarefa concluída antes de integrar sessão, API real e testar CSV/XLSX, 401,
duplicação, validação parcial e publicação ponta a ponta.
