import type { Metadata } from "next";
import { EmConstrucao, PageHeading } from "@/components/PageHeading";

export const metadata: Metadata = { title: "Séries históricas" };

export default function SeriesPage() {
  return (
    <>
      <PageHeading title="Séries temporais e indicadores públicos" description="Consulta aberta das séries históricas do município." />
      <EmConstrucao issue="do M5 (UC02 e UC03)" />
    </>
  );
}
