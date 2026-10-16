"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMemo } from "react";
import { ExportarDados } from "@/components/ExportarDados";
import { FonteAtualizacao, GraficoSerie, pontosDoGrafico, ultimaAtualizacao } from "@/components/GraficoSerie";
import { Carregando, Erro, Vazio } from "@/components/dashboard/Estados";
import { formatarPeriodo, rotuloSetor } from "@/lib/format";
import type { Atualizacao, Indicador, PontoSerie } from "@/lib/types";
import { ehNaoEncontrado, useApi } from "@/lib/useApi";

const campo =
  "min-h-11 w-full rounded-lg border border-outline-variant bg-white px-3 text-sm text-on-surface disabled:opacity-60";

/** Consulta de séries (UC02): indicador, intervalo de períodos e setor, com os filtros na URL. */
export function Series() {
  const catalogo = useApi<Indicador[]>("/indicadores");
  const meta = useApi<Atualizacao>("/meta/atualizacao");

  if (catalogo.estado.status === "erro") {
    return <Erro mensagem="Não foi possível carregar os indicadores. Verifique sua conexão e tente novamente." aoTentarNovamente={catalogo.recarregar} />;
  }
  if (catalogo.estado.status === "carregando") {
    return <Carregando rotulo="Carregando indicadores" className="h-96" />;
  }
  if (catalogo.estado.dados.length === 0) {
    return <Vazio>Ainda não há indicadores publicados. Volte em breve.</Vazio>;
  }

  // 404 de /meta/atualizacao = nada publicado ainda; nesse caso a data vem dos próprios pontos.
  const dadosMeta = meta.estado.status === "ok" ? meta.estado.dados : null;
  const metaIndisponivel = meta.estado.status === "erro" && !ehNaoEncontrado(meta.estado.erro);

  return (
    <div className="space-y-3">
      <ConsultaSerie catalogo={catalogo.estado.dados} meta={dadosMeta} />
      {metaIndisponivel ? (
        <p className="text-xs text-on-surface-variant">A data da última atualização não pôde ser consultada agora.</p>
      ) : null}
    </div>
  );
}

function ConsultaSerie({ catalogo, meta }: { catalogo: Indicador[]; meta: Atualizacao | null }) {
  const busca = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();

  const ind = catalogo.find((i) => i.indicador_id === busca.get("indicador")) ?? catalogo[0];

  // Série completa do indicador: só para saber quais períodos e setores existem e montar as opções.
  const dominio = useApi<PontoSerie[]>("/series", { indicador: ind.indicador_id });
  const pontosDominio = useMemo(() => (dominio.estado.status === "ok" ? dominio.estado.dados : []), [dominio.estado]);
  const periodos = useMemo(() => Array.from(new Set(pontosDominio.map((p) => p.periodo))).sort(), [pontosDominio]);
  const setores = useMemo(() => {
    const lista = Array.from(new Set(pontosDominio.map((p) => p.setor)));
    return lista.sort((a, b) => (a === "total" ? -1 : b === "total" ? 1 : a.localeCompare(b)));
  }, [pontosDominio]);

  // Valores da URL só valem se existirem na série; um link antigo ou editado à mão cai no padrão.
  let de = valido(busca.get("de"), periodos);
  let ate = valido(busca.get("ate"), periodos);
  if (de && ate && de > ate) {
    de = null;
    ate = null;
  }
  const setorPadrao = setores.includes("total") ? "total" : (setores[0] ?? null);
  const setor = valido(busca.get("setor"), setores) ?? setorPadrao;
  const filtrando = de !== null || ate !== null || setor !== setorPadrao;

  const consulta = useApi<PontoSerie[]>(dominio.estado.status === "ok" && setor ? "/series" : null, {
    indicador: ind.indicador_id,
    de,
    ate,
    setor,
  });
  const pontos = useMemo(() => (consulta.estado.status === "ok" ? consulta.estado.dados : []), [consulta.estado]);
  const dados = useMemo(() => (setor ? pontosDoGrafico(pontos, setor, ind.periodicidade) : []), [pontos, setor, ind.periodicidade]);

  const fonte = pontos[0]?.fonte ?? ind.fonte;
  const atualizadoEm = ultimaAtualizacao(meta?.gerado_em, pontos);
  const rotuloIntervalo =
    de || ate
      ? `${de ? formatarPeriodo(de, ind.periodicidade) : "início da série"} a ${ate ? formatarPeriodo(ate, ind.periodicidade) : "último período"}`
      : "Todo o período";

  /** Grava os filtros na URL (link compartilhável). Valor vazio remove o parâmetro. */
  function atualizar(mudancas: Record<string, string | null>) {
    const nova = new URLSearchParams(busca.toString());
    for (const [chave, valor] of Object.entries(mudancas)) {
      if (valor) nova.set(chave, valor);
      else nova.delete(chave);
    }
    const query = nova.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  }
  const limparFiltros = () => atualizar({ de: null, ate: null, setor: null });
  const semDominio = dominio.estado.status !== "ok" || periodos.length === 0;

  return (
    <section aria-labelledby="titulo-consulta" className="rounded-xl border border-outline-variant bg-white p-4 md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="titulo-consulta" className="text-xl font-semibold">Parâmetros de consulta</h2>
        <button
          type="button"
          onClick={limparFiltros}
          disabled={!filtrando}
          className="min-h-11 rounded-lg px-2 text-sm font-semibold text-primary disabled:opacity-50"
        >
          Redefinir filtros
        </button>
      </div>

      <form className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(e) => e.preventDefault()} aria-label="Filtros da série">
        <label className="space-y-1 text-xs font-semibold text-on-surface-variant">
          Indicador
          <select
            className={campo}
            value={ind.indicador_id}
            onChange={(e) => atualizar({ indicador: e.target.value, de: null, ate: null, setor: null })}
          >
            {catalogo.map((i) => (
              <option key={i.indicador_id} value={i.indicador_id}>{i.nome}</option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-xs font-semibold text-on-surface-variant">
          De
          <select className={campo} value={de ?? ""} onChange={(e) => atualizar({ de: e.target.value })} disabled={semDominio}>
            <option value="">Início da série</option>
            {periodos.filter((p) => !ate || p <= ate).map((p) => (
              <option key={p} value={p}>{formatarPeriodo(p, ind.periodicidade)}</option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-xs font-semibold text-on-surface-variant">
          Até
          <select className={campo} value={ate ?? ""} onChange={(e) => atualizar({ ate: e.target.value })} disabled={semDominio}>
            <option value="">Último período</option>
            {periodos.filter((p) => !de || p >= de).map((p) => (
              <option key={p} value={p}>{formatarPeriodo(p, ind.periodicidade)}</option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-xs font-semibold text-on-surface-variant">
          Setor
          <select
            className={campo}
            value={setor ?? ""}
            onChange={(e) => atualizar({ setor: e.target.value === setorPadrao ? null : e.target.value })}
            disabled={setores.length <= 1}
          >
            {(setores.length ? setores : ["total"]).map((s) => (
              <option key={s} value={s}>{rotuloSetor(s)}</option>
            ))}
          </select>
        </label>
      </form>

      {consulta.estado.status === "ok" && dados.length > 0 && setor ? (
        <div className="mt-4">
          <ExportarDados
            dados={{
              indicador: { id: ind.indicador_id, nome: ind.nome, unidade: ind.unidade, periodicidade: ind.periodicidade },
              filtros: { setor, periodo: rotuloIntervalo },
              fonte,
              atualizadoEm: atualizadoEm ?? null,
              pontos: dados.map((d) => ({ periodo: d.periodo, valor: d.valor })),
            }}
          />
        </div>
      ) : null}

      <div className="mt-4" aria-live="polite">
        {dominio.estado.status === "erro" ? (
          <Erro mensagem="Não foi possível carregar a série deste indicador." aoTentarNovamente={dominio.recarregar} />
        ) : dominio.estado.status === "ok" && periodos.length === 0 ? (
          <Vazio>Ainda não há publicação para este indicador. Volte em breve.</Vazio>
        ) : consulta.estado.status === "erro" ? (
          <Erro mensagem="Não foi possível carregar a série com estes filtros." aoTentarNovamente={consulta.recarregar} />
        ) : consulta.estado.status === "carregando" ? (
          <Carregando rotulo="Carregando série histórica" className="h-72" />
        ) : dados.length === 0 ? (
          <Vazio>
            <p>
              Ainda não há publicação para o filtro escolhido ({ind.nome}
              {setor ? ` · ${rotuloSetor(setor)}` : ""} · {rotuloIntervalo}). Tente ampliar o intervalo ou escolher outro setor.
            </p>
            {filtrando ? (
              <button type="button" onClick={limparFiltros} className="mt-3 min-h-11 font-semibold text-primary">
                Limpar filtros
              </button>
            ) : null}
          </Vazio>
        ) : (
          <GraficoSerie ind={ind} dados={dados} />
        )}
      </div>

      <FonteAtualizacao fonte={fonte} atualizadoEm={atualizadoEm} />
    </section>
  );
}

function valido(valor: string | null, opcoes: string[]) {
  return valor && opcoes.includes(valor) ? valor : null;
}
