import type { Metadata } from "next";
import { EmConstrucao, PageHeading } from "@/components/PageHeading";

export const metadata: Metadata = { title: "Sobre o Observatório" };

export default function SobrePage() {
  return (
    <>
      <PageHeading title="Sobre o Observatório" description="Iniciativa de transparência pública do turismo municipal." />
      <EmConstrucao issue="do M5" />
    </>
  );
}
