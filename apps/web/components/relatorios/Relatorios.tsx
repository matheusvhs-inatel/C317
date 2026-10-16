"use client";

import { useMemo, useState } from "react";
import { Download, FileText } from "lucide-react";
import { urlDaApi } from "@/lib/api";
import type { Relatorio } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { Carregando, Erro, Vazio } from "@/components/dashboard/Estados";

const campo = "min-h-11 w-full rounded-lg border border-outline-variant bg-white px-3 text-sm text-on-surface";

export function Relatorios() {
  const [ano, setAno] = useState("");
  const [tag, setTag] = useState("");

  // Lista completa (sem filtro) só para montar as opções dos seletores; a lista exibida usa os filtros da API.
  const todos = useApi<Relatorio[]>("/relatorios");
  const lista = useApi<Relatorio[]>("/relatorios", { ano, tag });

  const { anos, tags } = useMemo(() => {
    const base = todos.estado.status === "ok" ? todos.estado.dados : [];
    return {
      anos: Array.from(new Set(base.map((r) => r.ano))).sort((a, b) => b - a),
      tags: Array.from(new Set(base.flatMap((r) => r.tags))).sort((a, b) => a.localeCompare(b)),
    };
  }, [todos.estado]);

  const filtrando = ano !== "" || tag !== "";

  return (
    <div className="space-y-6">
      <form className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end" onSubmit={(e) => e.preventDefault()} aria-label="Filtros">
        <label className="space-y-1 text-xs font-semibold text-on-surface-variant">
          Ano
          <select className={campo} value={ano} onChange={(e) => setAno(e.target.value)}>
            <option value="">Todos os anos</option>
            {anos.map((a) => (
              <option key={a} value={a}>{a}</option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-xs font-semibold text-on-surface-variant">
          Tema
          <select className={campo} value={tag} onChange={(e) => setTag(e.target.value)}>
            <option value="">Todos os temas</option>
            {tags.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
        </label>
        <button
          type="button"
          onClick={() => { setAno(""); setTag(""); }}
          disabled={!filtrando}
          className="min-h-11 rounded-lg border border-outline-variant bg-white px-4 text-sm font-semibold text-primary disabled:opacity-50"
        >
          Limpar filtros
        </button>
      </form>

      <section aria-label="Relatórios" aria-live="polite">
        {lista.estado.status === "carregando" ? (
          <div className="space-y-3">
            <Carregando rotulo="Carregando relatórios" className="h-28" />
            <Carregando rotulo="" className="h-28" />
          </div>
        ) : lista.estado.status === "erro" ? (
          <Erro mensagem="Não foi possível carregar os relatórios. Verifique sua conexão e tente novamente." aoTentarNovamente={lista.recarregar} />
        ) : lista.estado.dados.length === 0 ? (
          <Vazio>
            {filtrando ? "Nenhum relatório encontrado para os filtros escolhidos." : "Ainda não há relatórios publicados."}
          </Vazio>
        ) : (
          <>
            <p className="mb-3 text-sm text-on-surface-variant">
              {lista.estado.dados.length} {lista.estado.dados.length === 1 ? "relatório" : "relatórios"}
            </p>
            <ul className="space-y-3">
              {lista.estado.dados.map((r) => (
                <li key={r.id} className="flex flex-col gap-4 rounded-xl border border-outline-variant bg-white p-4 md:flex-row md:items-center md:p-5">
                  <FileText aria-hidden className="hidden size-8 shrink-0 text-secondary md:block" />
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <p className="text-xs font-semibold uppercase tracking-wide text-secondary">
                      Nº {r.numero} · {r.ano}
                    </p>
                    <h2 className="text-lg font-semibold leading-snug">{r.titulo}</h2>
                    {r.resumo ? <p className="text-sm text-on-surface-variant">{r.resumo}</p> : null}
                    {r.tags.length ? (
                      <ul aria-label="Temas" className="flex flex-wrap gap-1.5 pt-1">
                        {r.tags.map((t) => (
                          <li key={t} className="rounded-full bg-surface-container px-2.5 py-0.5 text-xs text-on-surface-variant">{t}</li>
                        ))}
                      </ul>
                    ) : null}
                  </div>
                  <a
                    href={urlDaApi(`/relatorios/${r.id}/download`)}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-white"
                  >
                    <Download aria-hidden className="size-4" />
                    Baixar PDF
                    <span className="sr-only">: {r.titulo}</span>
                  </a>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
    </div>
  );
}
