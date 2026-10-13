"use client";

import { useMemo } from "react";
import { ehNaoEncontrado, useApi } from "@/lib/useApi";
import type { Atualizacao, Indicador, ResumoCard } from "@/lib/types";
import { EvolucaoTemporal } from "./EvolucaoTemporal";
import { Carregando, Erro, Vazio } from "./Estados";
import { ResumoCards } from "./ResumoCards";

export function Dashboard() {
  const catalogo = useApi<Indicador[]>("/indicadores");
  const resumo = useApi<ResumoCard[]>("/dashboard/resumo");
  const meta = useApi<Atualizacao>("/meta/atualizacao");

  const mapa = useMemo(
    () => new Map((catalogo.estado.status === "ok" ? catalogo.estado.dados : []).map((i) => [i.indicador_id, i])),
    [catalogo.estado],
  );
  const recarregarTudo = () => {
    catalogo.recarregar();
    resumo.recarregar();
    meta.recarregar();
  };

  if (catalogo.estado.status === "erro" || resumo.estado.status === "erro") {
    return <Erro mensagem="Não foi possível carregar os indicadores. Verifique sua conexão e tente novamente." aoTentarNovamente={recarregarTudo} />;
  }
  if (catalogo.estado.status === "carregando" || resumo.estado.status === "carregando") {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-3 min-[420px]:grid-cols-2 lg:grid-cols-3 lg:gap-4">
          {Array.from({ length: 6 }, (_, i) => (
            <Carregando key={i} rotulo={i === 0 ? "Carregando indicadores" : ""} className="h-28" />
          ))}
        </div>
        <Carregando rotulo="" className="h-96" />
      </div>
    );
  }

  const lista = catalogo.estado.dados;
  const cards = resumo.estado.dados.filter((c) => mapa.has(c.indicador_id));
  if (lista.length === 0) {
    return <Vazio>Ainda não há indicadores publicados. Volte em breve.</Vazio>;
  }

  // 404 de /meta/atualizacao = nada publicado ainda; outros erros também não devem derrubar o painel.
  const dadosMeta = meta.estado.status === "ok" ? meta.estado.dados : null;
  const metaIndisponivel = meta.estado.status === "erro" && !ehNaoEncontrado(meta.estado.erro);

  return (
    <div className="space-y-6">
      {cards.length ? <ResumoCards cards={cards} catalogo={mapa} /> : <Vazio>Ainda não há valores de resumo publicados.</Vazio>}
      <EvolucaoTemporal catalogo={lista} inicial={(cards[0] ?? { indicador_id: lista[0].indicador_id }).indicador_id} meta={dadosMeta} />
      {metaIndisponivel ? (
        <p className="text-xs text-on-surface-variant">A data da última atualização não pôde ser consultada agora.</p>
      ) : null}
    </div>
  );
}
