import Link from "next/link";
import { BarChart3 } from "lucide-react";
import { TopNav } from "@/components/NavLinks";

export function Header() {
  return (
    <header className="bg-brand-gradient pt-[env(safe-area-inset-top)] text-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 md:px-6">
        <Link href="/" className="flex min-h-11 items-center gap-3">
          <span className="grid size-10 place-items-center rounded-lg bg-white/20">
            <BarChart3 aria-hidden className="size-5" />
          </span>
          <span className="leading-tight">
            <span className="block text-base font-bold md:text-lg">Observatório do Turismo</span>
            <span className="block text-xs text-white">Santa Rita do Sapucaí · MG</span>
          </span>
        </Link>
        <TopNav />
      </div>
    </header>
  );
}
