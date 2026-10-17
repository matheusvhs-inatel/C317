import Link from "next/link";
import { ArrowDownRight, ArrowRight, ArrowUpRight, Minus } from "lucide-react";
import { formatarPeriodo, formatarVariacao, valorEUnidade } from "@/lib/format";
import type { Indicador, ResumoCard } from "@/lib/types";
export function ResumoCards({ cards, catalogo }: { cards: ResumoCard[]; catalogo: Map<string, Indicador> }) {
  return <ul aria-label="Resumo dos indicadores" className="indicator-grid">{cards.map((card) => {
    const ind = catalogo.get(card.indicador_id);
    const { texto, sufixo, unidade } = valorEUnidade(card.valor_atual, ind?.unidade ?? "");
    const variacao = formatarVariacao(card.variacao_pct);
    const sinal = card.variacao_pct === null ? 0 : Math.sign(card.variacao_pct);
    const Icon = sinal > 0 ? ArrowUpRight : sinal < 0 ? ArrowDownRight : Minus;
    return <li key={card.indicador_id} className="indicator-cell">
      <div className="indicator-label"><h3>{ind?.nome ?? card.indicador_id}</h3><span>{formatarPeriodo(card.periodo_ref, ind?.periodicidade)}</span></div>
      <p className="indicator-value">{texto}{sufixo}{unidade ? <span>{unidade}</span> : null}</p>
      <div className="indicator-footer"><p className="indicator-change"><Icon size={15} aria-hidden />{variacao ?? "Sem comparação"}{variacao ? <span>ante período anterior</span> : null}</p>
        <Link href={`/series?indicador=${encodeURIComponent(card.indicador_id)}`} aria-label={`Consultar série de ${ind?.nome ?? card.indicador_id}`}><ArrowRight size={17} aria-hidden /></Link>
      </div>
    </li>;
  })}</ul>;
}
