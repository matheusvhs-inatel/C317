"use client";

import { Info } from "lucide-react";
import type { Indicador } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { Carregando, Erro, Vazio } from "@/components/dashboard/Estados";

const PERIODICIDADE: Record<string, string> = {
  mensal: "Mensal",
  anual: "Anual",
  trimestral: "Trimestral",
  semestral: "Semestral",
  diaria: "Diária",
  diária: "Diária",
};

function rotuloPeriodicidade(valor: string) {
  return PERIODICIDADE[valor.toLowerCase()] ?? valor.charAt(0).toUpperCase() + valor.slice(1);
}

function Campo({ rotulo, children }: { rotulo: string; children: React.ReactNode }) {
  return (
    <div className="space-y-0.5">
      <dt className="text-xs font-semibold uppercase tracking-wide text-on-surface-variant">{rotulo}</dt>
      <dd className="text-sm text-on-surface">{children}</dd>
    </div>
  );
}

export function Metodologia() {
  const { estado, recarregar } = useApi<Indicador[]>("/indicadores");

  return (
    <div className="space-y-6">
      <aside
        aria-labelledby="titulo-fnrh"
        className="flex gap-3 rounded-xl border border-outline-variant bg-surface-low p-4 text-sm md:p-5"
      >
        <Info aria-hidden className="mt-0.5 size-5 shrink-0 text-primary" />
        <div className="space-y-1">
          <h2 id="titulo-fnrh" className="font-semibold">Sobre a FNRH</h2>
          <p className="text-on-surface-variant">
            A FNRH (Ficha Nacional de Registro de Hóspedes) é um sistema federal. A plataforma do Observatório{" "}
            <strong className="font-semibold text-on-surface">não ingere esses dados</strong>: os indicadores abaixo
            vêm das fontes indicadas em cada um.
          </p>
        </div>
      </aside>

      <section aria-labelledby="titulo-catalogo">
        <h2 id="titulo-catalogo" className="mb-3 text-xl font-semibold">Catálogo de indicadores</h2>

        {estado.status === "carregando" ? (
          <div className="space-y-3">
            <Carregando rotulo="Carregando indicadores" className="h-40" />
            <Carregando rotulo="" className="h-40" />
          </div>
        ) : estado.status === "erro" ? (
          <Erro mensagem="Não foi possível carregar o catálogo de indicadores. Verifique sua conexão e tente novamente." aoTentarNovamente={recarregar} />
        ) : estado.dados.length === 0 ? (
          <Vazio>Ainda não há indicadores publicados.</Vazio>
        ) : (
          <>
            <p className="mb-3 text-sm text-on-surface-variant">
              {estado.dados.length} {estado.dados.length === 1 ? "indicador" : "indicadores"}
            </p>
            <ul className="space-y-3">
              {estado.dados.map((i) => (
                <li key={i.indicador_id} className="rounded-xl border border-outline-variant bg-white p-4 md:p-5">
                  <h3 className="text-lg font-semibold leading-snug">{i.nome}</h3>
                  {i.descricao ? <p className="mt-1 text-sm text-on-surface-variant">{i.descricao}</p> : null}
                  <dl className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <Campo rotulo="Unidade">{i.unidade}</Campo>
                    <Campo rotulo="Periodicidade">{rotuloPeriodicidade(i.periodicidade)}</Campo>
                    <Campo rotulo="Fonte">{i.fonte}</Campo>
                    <Campo rotulo="Metodologia">{i.metodologia ?? "Não informada"}</Campo>
                  </dl>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
    </div>
  );
}
