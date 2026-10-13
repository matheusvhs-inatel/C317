import type { Metadata } from "next";
import { EmConstrucao, PageHeading } from "@/components/PageHeading";

export const metadata: Metadata = { title: "Relatórios" };

export default function RelatoriosPage() {
  return (
    <>
      <PageHeading title="Relatórios e publicações públicas" description="Documentos técnicos e boletins periódicos para download." />
      <EmConstrucao issue="#23 (UC04 e UC05)" />
    </>
  );
}
