import type { Metadata } from "next";
import { PageHeading } from "@/components/PageHeading";
import { Relatorios } from "@/components/relatorios/Relatorios";

export const metadata: Metadata = { title: "Relatórios" };

export default function RelatoriosPage() {
  return (
    <>
      <PageHeading title="Relatórios e publicações públicas" description="Documentos técnicos e boletins periódicos para download." />
      <Relatorios />
    </>
  );
}
