"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { PainelShell } from "@/components/admin/PainelShell";
import { Carregando } from "@/components/dashboard/Estados";
import { useAuth } from "@/lib/AuthContext";

/**
 * Guarda de rota do painel: sem sessão válida, vai para o login.
 * Isto é a camada de experiência; a proteção de verdade é a da API, que devolve 401 sem token válido.
 */
export default function PainelLayout({ children }: { children: React.ReactNode }) {
  const { status, motivoSaida } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "anonimo") {
      router.replace(motivoSaida === "expirada" ? "/admin/login?motivo=expirada" : "/admin/login");
    }
  }, [status, motivoSaida, router]);

  if (status !== "autenticado") {
    return (
      <div className="mx-auto max-w-6xl p-6">
        <Carregando rotulo="Verificando sessão" className="h-40" />
      </div>
    );
  }

  return <PainelShell>{children}</PainelShell>;
}
