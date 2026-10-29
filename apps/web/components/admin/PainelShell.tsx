"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ExternalLink, LogOut, ShieldCheck } from "lucide-react";
import { useAuth } from "@/lib/AuthContext";

const ROTULO_PAPEL = { admin: "Administrador", editor: "Editor" } as const;

const NAV = [
  { href: "/admin", rotulo: "Início" },
  { href: "/admin/relatorios", rotulo: "Relatórios" },
  { href: "/admin/uploads", rotulo: "Planilhas" },
  { href: "/admin/auditoria", rotulo: "Auditoria" },
];

/** Moldura do painel administrativo: separada do portal público, com identificação e saída. */
export function PainelShell({ children }: { children: React.ReactNode }) {
  const { sessao, sair } = useAuth();
  const usuario = sessao?.usuario;
  const pathname = usePathname();

  return (
    <>
      <a
        href="#conteudo"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2"
      >
        Ir para o conteúdo
      </a>
      <header className="bg-brand-gradient text-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 md:px-6">
          <Link href="/admin" className="flex min-h-11 items-center gap-3">
            <span className="grid size-10 place-items-center rounded-lg bg-white/20">
              <ShieldCheck aria-hidden className="size-5" />
            </span>
            <span className="leading-tight">
              <span className="block text-base font-bold md:text-lg">Painel administrativo</span>
              <span className="block text-xs text-white/85">Observatório do Turismo SRS</span>
            </span>
          </Link>

          <div className="flex items-center gap-2">
            {usuario ? (
              <p className="hidden text-right text-sm leading-tight sm:block">
                <span className="block font-semibold">{usuario.nome}</span>
                <span className="block text-xs text-white/85">{ROTULO_PAPEL[usuario.papel] ?? usuario.papel}</span>
              </p>
            ) : null}
            <button
              type="button"
              onClick={() => sair()}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-white/20 px-3 text-sm font-semibold hover:bg-white/30"
            >
              <LogOut aria-hidden className="size-4" />
              Sair
            </button>
          </div>
        </div>
        <nav aria-label="Seções do painel" className="border-t border-white/15">
          <div className="mx-auto flex max-w-6xl flex-wrap gap-1 px-4 md:px-6">
            {NAV.map(({ href, rotulo }) => (
              <Link
                key={href}
                href={href}
                aria-current={pathname === href ? "page" : undefined}
                className={`inline-flex min-h-11 items-center px-3 text-sm font-semibold ${
                  pathname === href ? "bg-white/15" : "text-white/85 hover:bg-white/10"
                }`}
              >
                {rotulo}
              </Link>
            ))}
          </div>
        </nav>
      </header>

      <main id="conteudo" className="mx-auto min-h-[70dvh] max-w-6xl px-4 py-6 md:px-6">
        {children}
      </main>

      <footer className="border-t border-outline-variant bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-4 text-sm text-on-surface-variant md:px-6">
          <p>Área restrita aos gestores do Observatório.</p>
          <Link href="/" className="inline-flex min-h-11 items-center gap-1.5 font-semibold text-primary">
            Ver portal público
            <ExternalLink aria-hidden className="size-4" />
          </Link>
        </div>
      </footer>
    </>
  );
}
