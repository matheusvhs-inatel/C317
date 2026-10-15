import { RefreshCw } from "lucide-react";

export function Carregando({ rotulo, className = "h-32" }: { rotulo: string; className?: string }) {
  return (
    <div role="status" aria-live="polite" className={`animate-pulse rounded-xl bg-surface-container ${className}`}>
      <span className="sr-only">{rotulo}</span>
    </div>
  );
}

export function Erro({ mensagem, aoTentarNovamente }: { mensagem: string; aoTentarNovamente: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-start gap-3 rounded-xl border border-error/30 bg-error-container/40 p-4 text-sm">
      <p className="text-on-surface">{mensagem}</p>
      <button
        type="button"
        onClick={aoTentarNovamente}
        className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-4 font-semibold text-white"
      >
        <RefreshCw aria-hidden className="size-4" /> Tentar novamente
      </button>
    </div>
  );
}

export function Vazio({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-outline-variant bg-white p-6 text-sm text-on-surface-variant">
      {children}
    </div>
  );
}
