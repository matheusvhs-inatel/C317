"use client";

import { ChevronDown, Table2 } from "lucide-react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatarDataPublicacao, formatarNumero, formatarNumeroCompacto, formatarPeriodo } from "@/lib/format";
import type { Indicador, PontoSerie } from "@/lib/types";

export type PontoGrafico = { periodo: string; rotulo: string; valor: number };

/** Pontos de um setor prontos para o gráfico: sem valores nulos e em ordem de período. */
export function pontosDoGrafico(pontos: PontoSerie[], setor: string, periodicidade: string): PontoGrafico[] {
  return pontos
    .filter((p) => p.setor === setor && p.valor !== null)
    .sort((a, b) => a.periodo.localeCompare(b.periodo))
    .map((p) => ({ periodo: p.periodo, rotulo: formatarPeriodo(p.periodo, periodicidade), valor: p.valor as number }));
}

/**
 * Gráfico de uma série (barras para indicador anual, área para os demais) com a tabela dos mesmos
 * dados para leitores de tela. Usado no painel (UC01) e na consulta de séries (UC02).
 */
export function GraficoSerie({ ind, dados }: { ind: Indicador; dados: PontoGrafico[] }) {
  const sufixo = ind.unidade === "%" ? "%" : "";
  const titulo = `${ind.nome} — evolução ao longo do tempo`;

  const comum = {
    data: dados,
    margin: { top: 8, right: 12, bottom: 0, left: 0 },
  };
  const eixos = (
    <>
      <CartesianGrid strokeDasharray="3 3" stroke="#d5dfe6" vertical={false} />
      <XAxis dataKey="rotulo" tick={{ fontSize: "0.75rem", fill: "#536474" }} tickLine={false} axisLine={{ stroke: "#d5dfe6" }} minTickGap={16} />
      <YAxis
        tick={{ fontSize: "0.75rem", fill: "#536474" }}
        tickLine={false}
        axisLine={false}
        width={58}
        tickFormatter={(v: number) => `${formatarNumeroCompacto(v)}${sufixo}`}
      />
      <Tooltip
        contentStyle={{ border: "1px solid #d5dfe6", borderRadius: 6, fontSize: "0.75rem", boxShadow: "0 4px 16px #17364e12" }}
        formatter={(v) => [`${formatarNumero(Number(v))}${sufixo} ${ind.unidade === "%" ? "" : ind.unidade}`.trim(), ind.nome]}
        labelFormatter={(l) => String(l)}
      />
    </>
  );

  return (
    <>
      <div className="chart-caption"><span><span className="chart-key" aria-hidden />{ind.nome}</span><span>{dados.length} {dados.length === 1 ? "período" : "períodos"}</span></div>
      <div role="img" aria-label={`${titulo}. ${dados.length} pontos, de ${dados[0]?.rotulo} a ${dados.at(-1)?.rotulo}. Tabela de dados abaixo.`} className="series-chart">
        <ResponsiveContainer width="100%" height="100%">
          {ind.periodicidade === "anual" ? (
            <BarChart {...comum}>
              {eixos}
              <Bar dataKey="valor" fill="var(--color-chart-violet)" radius={[3, 3, 0, 0]} maxBarSize={72} isAnimationActive={false} />
            </BarChart>
          ) : (
            <AreaChart {...comum}>
              {eixos}
              <Area type="linear" dataKey="valor" stroke="var(--color-chart-violet)" strokeWidth={2.2} fill="var(--color-chart-cyan)" fillOpacity={0.25} dot={false} activeDot={{ r: 4 }} isAnimationActive={false} />
            </AreaChart>
          )}
        </ResponsiveContainer>
      </div>
      <details className="series-data-table">
        <summary><Table2 size={15} aria-hidden />Ver dados em tabela<ChevronDown size={14} className="table-chevron" aria-hidden /></summary>
        <table className="mt-2 w-full text-left">
          <caption className="sr-only">{titulo}</caption>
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
  );
}

/** Rodapé de todo gráfico: fonte e última atualização (transparência do dado público). */
export function FonteAtualizacao({ fonte, atualizadoEm }: { fonte: string; atualizadoEm: string | null | undefined }) {
  return (
    <p className="source-note"><span><strong>Fonte:</strong> {fonte}</span><span><strong>Última atualização:</strong> {formatarDataPublicacao(atualizadoEm)}</span></p>
  );
}

/** Data da última publicação: a de `/meta/atualizacao` ou, sem ela, a mais recente entre os pontos. */
export function ultimaAtualizacao(geradoEm: string | null | undefined, pontos: PontoSerie[]) {
  return geradoEm ?? pontos.map((p) => p.atualizado_em).sort().at(-1);
}
