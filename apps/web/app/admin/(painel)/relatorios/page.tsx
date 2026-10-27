"use client";

import { useMemo } from "react";
import { PublicarRelatorio } from "@/components/admin/PublicarRelatorio";
import { PageHeading } from "@/components/PageHeading";
import { useAuth } from "@/lib/AuthContext";
import { criarRelatoriosAdminApi } from "@/lib/admin/relatorios";

/** Envio de relatórios em PDF (#35). A guarda de rota está no layout do painel. */
export default function RelatoriosPage() {
  const { buscarAdmin } = useAuth();
  const api = useMemo(() => criarRelatoriosAdminApi(buscarAdmin), [buscarAdmin]);

  return (
    <>
      <PageHeading
        eyebrow="Área do gestor"
        title="Relatórios em PDF"
        description="Envie a versão final do documento. O relatório só aparece no portal depois que o pipeline publica a nova versão."
      />
      <PublicarRelatorio api={api} />
    </>
  );
}
