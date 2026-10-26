"use client";

import { usePathname } from "next/navigation";
import { BottomNav } from "@/components/NavLinks";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";

/**
 * Moldura do portal público (cabeçalho, rodapé e navegação).
 * O painel administrativo (/admin) tem layout próprio e não usa essa moldura.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  if (pathname === "/admin" || pathname.startsWith("/admin/")) return <>{children}</>;

  return (
    <>
      <a
        href="#conteudo"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2"
      >
        Ir para o conteúdo
      </a>
      <Header />
      <main id="conteudo" className="mx-auto min-h-[60dvh] max-w-6xl px-4 pt-6 md:px-6">
        {children}
      </main>
      <Footer />
      <BottomNav />
    </>
  );
}
