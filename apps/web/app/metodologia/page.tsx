import type { Metadata } from "next";
import { EmConstrucao, PageHeading } from "@/components/PageHeading";

export const metadata: Metadata = { title: "Metodologia e fontes" };

export default function MetodologiaPage() {
  return (
    <>
      <PageHeading title="Metodologia e fontes dos indicadores" description="Descrição, unidade, fonte e periodicidade de cada indicador." />
      <EmConstrucao issue="#24" />
    </>
  );
}
