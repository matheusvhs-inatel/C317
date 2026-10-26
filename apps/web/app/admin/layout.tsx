import type { Metadata } from "next";
import { AuthProvider } from "@/lib/AuthContext";

export const metadata: Metadata = {
  title: { default: "Painel administrativo", template: "%s · Painel administrativo" },
  // Área restrita: não deve aparecer em buscadores.
  robots: { index: false, follow: false },
};

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <AuthProvider>{children}</AuthProvider>;
}
