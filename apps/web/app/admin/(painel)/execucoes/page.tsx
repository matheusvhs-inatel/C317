import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { PageHeading } from "@/components/PageHeading";
import { Execucoes } from "@/components/admin/Execucoes";

export const metadata: Metadata = { title: "Execuções do pipeline" };

export default function ExecucoesPage() {
  return (
    <>
      <Link href="/admin" className="mb-3 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-primary">
        <ArrowLeft aria-hidden className="size-4" />
        Painel
      </Link>
      <PageHeading
        eyebrow="Painel administrativo"
        title="Execuções do pipeline"
        description="Acompanhe o processamento dos dados enviados: status, duração, upload de origem e o motivo das falhas."
      />
      <Execucoes />
    </>
  );
}
