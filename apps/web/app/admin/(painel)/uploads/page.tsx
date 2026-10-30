"use client";
import { useMemo } from "react";
import { PageHeading } from "@/components/PageHeading";
import { Uploads } from "@/components/admin/Uploads";
import { useAuth } from "@/lib/AuthContext";
import { criarUploadsApi } from "@/lib/admin/uploads";
export default function UploadsPage() {
  const { buscarAdmin } = useAuth();
  const api = useMemo(() => criarUploadsApi(buscarAdmin), [buscarAdmin]);
  return <>
    <PageHeading title="Planilhas e publicação" description="Envie dados agregados, confira a validação e solicite a atualização dos indicadores." />
    <Uploads api={api} />
  </>;
}
