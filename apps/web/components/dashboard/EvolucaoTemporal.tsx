"use client";

import { useMemo, useState } from "react";
import { rotuloSetor } from "@/lib/format";
import type { Atualizacao, Indicador, PontoSerie } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { ExportarDados } from "@/components/ExportarDados";
import { FonteAtualizacao, GraficoSerie, pontosDoGrafico, ultimaAtualizacao } from "@/components/GraficoSerie";
import { Carregando, Erro, Vazio } from "./Estados";

const JANELAS = [
  { valor: "todo", rotulo: "Todo o período", n: Infinity },
  { valor: "12", rotulo: "Últimos 12 períodos", n: 12 },
  { valor: "6", rotulo: "Últimos 6 períodos", n: 6 },
];

const campo =
  "min-h-11 w-full rounded-lg border border-outline-variant bg-white px-3 text-sm text-on-surface";

export function EvolucaoTemporal({
  catalogo,
  inicial,
  meta,
}: {
  catalogo: Indicador[];
  inicial: string;
  meta: Atualizacao | null;
}) {
  const [indicadorId, setIndicadorId] = useState(inicial);
  const [setorEscolhido, setSetorEscolhido] = useState("total");
  const [janela, setJanela] = useState("todo");
  const ind = catalogo.find((i) => i.indicador_id === indicadorId) ?? catalogo[0];
  const { estado, recarregar } = useApi<PontoSerie[]>("/series", { indicador: ind.indicador_id });

  const pontos = useMemo(() => (estado.status === "ok" ? estado.dados : []), [estado]);
  const setores = useMemo(() => {
    const lista = Array.from(new Set(pontos.map((p) => p.setor)));
    return lista.sort((a, b) => (a === "total" ? -1 : b === "total" ? 1 : a.localeCompare(b)));
  }, [pontos]);
  const setor = setores.includes(setorEscolhido) ? setorEscolhido : (setores[0] ?? "total");

  const dados = useMemo(() => {
    const n = JANELAS.find((j) => j.valor === janela)?.n ?? Infinity;
    const filtrados = pontosDoGrafico(pontos, setor, ind.periodicidade);
    return Number.isFinite(n) ? filtrados.slice(-n) : filtrados;
  }, [pontos, setor, janela, ind.periodicidade]);

  const fonte = pontos[0]?.fonte ?? ind.fonte;
  const atualizadoEm = ultimaAtualizacao(meta?.gerado_em, pontos);

  return (
    <section aria-labelledby="titulo-evolucao" className="rounded-xl border border-outline-variant bg-white p-4 md:p-6">
      <h2 id="titulo-evolucao" className="text-xl font-semibold">Evolução temporal</h2>

      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <label className="space-y-1 text-xs font-semibold text-on-surface-variant">
          Indicador
          <select className={campo} value={ind.indicador_id} onChange={(e) => { setIndicadorId(e.target.value); setSetorEscolhido("total"); }}>
            {catalogo.map((i) => (
              <option key={i.indicador_id} value={i.indicador_id}>{i.nome}</option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-xs font-semibold text-on-surface-variant">
          Setor
          <select className={campo} value={setor} onChange={(e) => setSetorEscolhido(e.target.value)} disabled={setores.length <= 1}>
            {(setores.length ? setores : ["total"]).map((s) => (
              <option key={s} value={s}>{rotuloSetor(s)}</option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-xs font-semibold text-on-surface-variant">
          Período
          <select className={campo} value={janela} onChange={(e) => setJanela(e.target.value)}>
            {JANELAS.map((j) => (
              <option key={j.valor} value={j.valor}>{j.rotulo}</option>
            ))}
          </select>
        </label>
      </div>

      {estado.status === "ok" && dados.length > 0 && (
        <div className="mt-3">
          <ExportarDados
            dados={{
              indicador: { id: ind.indicador_id, nome: ind.nome, unidade: ind.unidade, periodicidade: ind.periodicidade },
              filtros: { setor, periodo: JANELAS.find((j) => j.valor === janela)?.rotulo ?? "Todo o período" },
              fonte,
              atualizadoEm: atualizadoEm ?? null,
              pontos: dados.map((d) => ({ periodo: d.periodo, valor: d.valor })),
            }}
          />
        </div>
      )}

      <div className="mt-4">
        {estado.status === "carregando" ? (
          <Carregando rotulo="Carregando série histórica" className="h-72" />
        ) : estado.status === "erro" ? (
          <Erro mensagem="Não foi possível carregar a série deste indicador." aoTentarNovamente={recarregar} />
        ) : dados.length === 0 ? (
          <Vazio>Ainda não há dados publicados para este indicador{setor !== "total" ? " neste setor" : ""}.</Vazio>
        ) : (
          <GraficoSerie ind={ind} dados={dados} />
        )}
      </div>

      <FonteAtualizacao fonte={fonte} atualizadoEm={atualizadoEm} />
    </section>
  );
}
