"use client";

import { PublicarAgora } from "@/components/admin/PublicarAgora";
import { criarAuditoriaApi } from "@/lib/admin/auditoria";
import { useMemo } from "react";
import { PublicarRelatorio } from "@/components/admin/PublicarRelatorio";
import { PageHeading } from "@/components/PageHeading";
import { useAuth } from "@/lib/AuthContext";
import { criarRelatoriosAdminApi } from "@/lib/admin/relatorios";

/** Envio de relatórios em PDF (#35). A guarda de rota está no layout do painel. */
export default function RelatoriosPage() {
  const { buscarAdmin } = useAuth();
  const api = useMemo(() => criarRelatoriosAdminApi(buscarAdmin), [buscarAdmin]);

  const publicacao = useMemo(() => criarAuditoriaApi(buscarAdmin), [buscarAdmin]);

  return (
    <>
      <PageHeading
        eyebrow="Área do gestor"
        title="Relatórios em PDF"
        description="Envie o documento e clique em Publicar agora para atualizar o portal sem esperar pelo agendamento."
      />
      <PublicarRelatorio api={api} />
      <PublicarAgora publicar={publicacao.publicar} />
    </>
  );
}
