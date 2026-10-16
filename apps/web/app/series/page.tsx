import type { Metadata } from "next";
import { Suspense } from "react";
import { PageHeading } from "@/components/PageHeading";
import { Carregando } from "@/components/dashboard/Estados";
import { Series } from "@/components/series/Series";

export const metadata: Metadata = { title: "Séries históricas" };

export default function SeriesPage() {
  return (
    <>
      <PageHeading
        eyebrow="Painel de dados históricos"
        title="Séries temporais e indicadores públicos"
        description="Consulta aberta das séries históricas do município. Os filtros ficam no endereço da página, então o link pode ser compartilhado."
      />
      {/* Os filtros vêm da URL (useSearchParams), que só existe no navegador. */}
      <Suspense fallback={<Carregando rotulo="Carregando indicadores" className="h-96" />}>
        <Series />
      </Suspense>
    </>
  );
}
