import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { formatarPeriodo, formatarVariacao, valorEUnidade } from "@/lib/format";
import type { Indicador, ResumoCard } from "@/lib/types";

export function ResumoCards({ cards, catalogo }: { cards: ResumoCard[]; catalogo: Map<string, Indicador> }) {
  return (
    <ul aria-label="Resumo dos indicadores" className="grid grid-cols-1 gap-3 min-[420px]:grid-cols-2 lg:grid-cols-3 lg:gap-4">
      {cards.map((card) => {
        const ind = catalogo.get(card.indicador_id);
        const { texto, sufixo, unidade } = valorEUnidade(card.valor_atual, ind?.unidade ?? "");
        const variacao = formatarVariacao(card.variacao_pct);
        const sinal = card.variacao_pct === null ? 0 : Math.sign(card.variacao_pct);
        const Icone = sinal > 0 ? ArrowUpRight : sinal < 0 ? ArrowDownRight : Minus;
        const cor = sinal > 0 ? "text-emerald-700" : sinal < 0 ? "text-error" : "text-on-surface-variant";
        const tendencia = sinal > 0 ? "alta" : sinal < 0 ? "queda" : "estável";
        return (
          <li key={card.indicador_id} className="rounded-xl border border-outline-variant bg-white p-4">
            <p className="text-sm text-on-surface-variant">{ind?.nome ?? card.indicador_id}</p>
            <p className="mt-2 text-2xl font-bold md:text-3xl">
              {texto}
              {sufixo}
              {unidade ? <span className="ml-1.5 text-sm font-medium text-on-surface-variant">{unidade}</span> : null}
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-x-2 text-xs text-on-surface-variant">
              {variacao ? (
                <span className={`inline-flex items-center gap-0.5 font-semibold ${cor}`}>
                  <Icone aria-hidden className="size-4" />
                  <span className="sr-only">Variação em {tendencia}: </span>
                  {variacao}
                </span>
              ) : (
                <span>Sem variação</span>
              )}
              <span>· {formatarPeriodo(card.periodo_ref, ind?.periodicidade)}</span>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
