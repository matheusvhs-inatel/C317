"use client";

import { useMemo, useState } from "react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatarDataPublicacao, formatarNumero, formatarNumeroCompacto, formatarPeriodo, rotuloSetor } from "@/lib/format";
import type { Atualizacao, Indicador, PontoSerie } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { ExportarDados } from "@/components/ExportarDados";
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
    const filtrados = pontos
      .filter((p) => p.setor === setor && p.valor !== null)
      .sort((a, b) => a.periodo.localeCompare(b.periodo))
      .map((p) => ({ periodo: p.periodo, rotulo: formatarPeriodo(p.periodo, ind.periodicidade), valor: p.valor as number }));
    return Number.isFinite(n) ? filtrados.slice(-n) : filtrados;
  }, [pontos, setor, janela, ind.periodicidade]);

  const fonte = pontos[0]?.fonte ?? ind.fonte;
  const atualizadoEm = meta?.gerado_em ?? pontos.map((p) => p.atualizado_em).sort().at(-1);
  const sufixo = ind.unidade === "%" ? "%" : "";
  const tituloGrafico = `${ind.nome} — evolução ao longo do tempo`;

  const comum = {
    data: dados,
    margin: { top: 8, right: 12, bottom: 0, left: 0 },
  };
  const eixos = (
    <>
      <CartesianGrid strokeDasharray="3 3" stroke="#c3c6d5" vertical={false} />
      <XAxis dataKey="rotulo" tick={{ fontSize: 12, fill: "#434653" }} tickLine={false} axisLine={{ stroke: "#c3c6d5" }} minTickGap={16} />
      <YAxis
        tick={{ fontSize: 12, fill: "#434653" }}
        tickLine={false}
        axisLine={false}
        width={48}
        tickFormatter={(v: number) => `${formatarNumeroCompacto(v)}${sufixo}`}
      />
      <Tooltip
        formatter={(v) => [`${formatarNumero(Number(v))}${sufixo} ${ind.unidade === "%" ? "" : ind.unidade}`.trim(), ind.nome]}
        labelFormatter={(l) => String(l)}
      />
    </>
  );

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
          <>
            <div role="img" aria-label={`${tituloGrafico}. ${dados.length} pontos, de ${dados[0].rotulo} a ${dados.at(-1)?.rotulo}. Tabela de dados abaixo.`} className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                {ind.periodicidade === "anual" ? (
                  <BarChart {...comum}>
                    {eixos}
                    <Bar dataKey="valor" fill="#6c5ce0" radius={[6, 6, 0, 0]} maxBarSize={72} />
                  </BarChart>
                ) : (
                  <AreaChart {...comum}>
                    <defs>
                      <linearGradient id="areaBrand" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#6c5ce0" stopOpacity={0.35} />
                        <stop offset="100%" stopColor="#0a4aad" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    {eixos}
                    <Area type="monotone" dataKey="valor" stroke="#0a4aad" strokeWidth={2.5} fill="url(#areaBrand)" dot={{ r: 3 }} />
                  </AreaChart>
                )}
              </ResponsiveContainer>
            </div>
            <details className="mt-3 text-sm">
              <summary className="min-h-11 cursor-pointer py-2 font-semibold text-primary">Ver dados em tabela</summary>
              <table className="mt-2 w-full text-left">
                <caption className="sr-only">{tituloGrafico}</caption>
                <thead>
                  <tr className="border-b border-outline-variant text-on-surface-variant">
                    <th scope="col" className="py-1.5 pr-4 font-semibold">Período</th>
                    <th scope="col" className="py-1.5 font-semibold">Valor ({ind.unidade})</th>
                  </tr>
                </thead>
                <tbody>
                  {dados.map((d) => (
                    <tr key={d.periodo} className="border-b border-outline-variant/50">
                      <td className="py-1.5 pr-4">{d.rotulo}</td>
                      <td className="py-1.5">{formatarNumero(d.valor)}{sufixo}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          </>
        )}
      </div>

      <p className="mt-4 border-t border-outline-variant pt-3 text-xs text-on-surface-variant">
        <strong className="font-semibold">Fonte:</strong> {fonte}
        <span aria-hidden> · </span>
        <br className="sm:hidden" />
        <strong className="font-semibold">Última atualização:</strong> {formatarDataPublicacao(atualizadoEm)}
      </p>
    </section>
  );
}
