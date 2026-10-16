import type { Metadata } from "next";
import { PageHeading } from "@/components/PageHeading";
import { Metodologia } from "@/components/metodologia/Metodologia";

export const metadata: Metadata = { title: "Metodologia e fontes" };

export default function MetodologiaPage() {
  return (
    <>
      <PageHeading title="Metodologia e fontes dos indicadores" description="Descrição, unidade, fonte, metodologia e periodicidade de cada indicador." />
      <Metodologia />
    </>
  );
}
