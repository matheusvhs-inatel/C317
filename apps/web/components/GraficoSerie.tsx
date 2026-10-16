"use client";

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
    <>
      <div role="img" aria-label={`${titulo}. ${dados.length} pontos, de ${dados[0]?.rotulo} a ${dados.at(-1)?.rotulo}. Tabela de dados abaixo.`} className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          {ind.periodicidade === "anual" ? (
            <BarChart {...comum}>
              {eixos}
              <Bar dataKey="valor" fill="#6c5ce0" radius={[6, 6, 0, 0]} maxBarSize={72} isAnimationActive={false} />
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
              <Area type="monotone" dataKey="valor" stroke="#0a4aad" strokeWidth={2.5} fill="url(#areaBrand)" dot={{ r: 3 }} isAnimationActive={false} />
            </AreaChart>
          )}
        </ResponsiveContainer>
      </div>
      <details className="mt-3 text-sm">
        <summary className="min-h-11 cursor-pointer py-2 font-semibold text-primary">Ver dados em tabela</summary>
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
    <p className="mt-4 border-t border-outline-variant pt-3 text-xs text-on-surface-variant">
      <strong className="font-semibold">Fonte:</strong> {fonte}
      <span aria-hidden> · </span>
      <br className="sm:hidden" />
      <strong className="font-semibold">Última atualização:</strong> {formatarDataPublicacao(atualizadoEm)}
    </p>
  );
}

/** Data da última publicação: a de `/meta/atualizacao` ou, sem ela, a mais recente entre os pontos. */
export function ultimaAtualizacao(geradoEm: string | null | undefined, pontos: PontoSerie[]) {
  return geradoEm ?? pontos.map((p) => p.atualizado_em).sort().at(-1);
}
