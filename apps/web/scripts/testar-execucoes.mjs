// Teste unitário do módulo de execuções. O Node 24 já executa o .ts direto (type stripping),
// então o teste não precisa de framework nem do Next no ar.
//   node scripts/testar-execucoes.mjs
import assert from "node:assert/strict";
import { caminhoDaLista, normalizarPagina, TAMANHO_PAGINA } from "../lib/execucoes.ts";

assert.equal(TAMANHO_PAGINA, 20);

// O offset navega além das 100 primeiras execuções que o antigo "limite máximo" escondia.
assert.equal(caminhoDaLista(0), "/admin/execucoes?limite=" + (TAMANHO_PAGINA + 1) + "&offset=0");
assert.equal(caminhoDaLista(100), "/admin/execucoes?limite=" + (TAMANHO_PAGINA + 1) + "&offset=100");

const execucao = (id, iso = "2026-10-30T12:00:00Z") => ({ id, iniciado_em: iso });
const cheia = Array.from({ length: TAMANHO_PAGINA + 1 }, (_, i) => execucao(TAMANHO_PAGINA + 1 - i));

// A linha extra indica próxima página e fica fora da lista exibida.
const pagina = normalizarPagina(cheia);
assert.equal(pagina.execucoes.length, TAMANHO_PAGINA);
assert.equal(pagina.temMais, true);
assert.equal(pagina.execucoes.at(-1).id, 2);

// Sem linha extra: fim do histórico, e a ordenação mais recente primeiro é garantida.
assert.equal(normalizarPagina(cheia.slice(0, TAMANHO_PAGINA)).temMais, false);
assert.equal(normalizarPagina([execucao(1, "2026-10-29T12:00:00Z"), execucao(2)]).execucoes[0].id, 2);
assert.deepEqual(normalizarPagina({ nao: "lista" }), { execucoes: [], temMais: false });

console.log("Paginação das execuções: offset, corte da linha extra e fim do histórico OK");
