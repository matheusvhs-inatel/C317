import type { Metadata } from "next";
import { Suspense } from "react";
import { FormularioLogin } from "@/components/admin/FormularioLogin";

export const metadata: Metadata = { title: "Entrar" };

export default function LoginPage() {
  // useSearchParams (aviso de sessão expirada) exige Suspense na geração estática.
  return (
    <Suspense>
      <FormularioLogin />
    </Suspense>
  );
}
