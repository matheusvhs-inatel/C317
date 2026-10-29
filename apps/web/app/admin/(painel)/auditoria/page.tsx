"use client";

import { useMemo } from "react";
import { TrilhaAuditoria } from "@/components/admin/TrilhaAuditoria";
import { PageHeading } from "@/components/PageHeading";
import { useAuth } from "@/lib/AuthContext";
import { criarAuditoriaApi } from "@/lib/admin/auditoria";

/** Trilha de auditoria (#36). A guarda de rota está no layout do painel. */
export default function AuditoriaPage() {
  const { buscarAdmin } = useAuth();
  const api = useMemo(() => criarAuditoriaApi(buscarAdmin), [buscarAdmin]);

  return (
    <>
      <PageHeading
        eyebrow="Área do gestor"
        title="Auditoria"
        description="Quem recebeu e publicou cada planilha e relatório, e quando. É o histórico que se mantém entre mudanças de gestão."
      />
      <TrilhaAuditoria api={api} />
    </>
  );
}
