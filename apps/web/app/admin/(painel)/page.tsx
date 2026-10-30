"use client";

import Link from "next/link";
import { FileText, FileUp, History, Workflow } from "lucide-react";
import { PageHeading } from "@/components/PageHeading";
import { useAuth } from "@/lib/AuthContext";

const ROTULO_PAPEL = { admin: "administrador", editor: "editor" } as const;

export default function PainelInicialPage() {
  const { sessao } = useAuth();
  if (!sessao) return null;

  const { usuario, expiraEm } = sessao;
  const validaAte = new Date(expiraEm).toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "America/Sao_Paulo",
  });

  return (
    <>
      <PageHeading
        eyebrow="Área do gestor"
        title={`Olá, ${usuario.nome}`}
        description={`Você está conectado como ${ROTULO_PAPEL[usuario.papel] ?? usuario.papel}. Sua sessão é válida até as ${validaAte}.`}
      />
      <ul aria-label="Seções do painel" className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-4">
        <li>
          <Link href="/admin/uploads" className="block h-full rounded-xl border border-outline-variant bg-white p-5 transition-colors hover:border-primary hover:bg-surface-low">
            <div className="flex items-start gap-3"><FileUp aria-hidden className="mt-0.5 size-6 shrink-0 text-secondary" />
              <div className="space-y-1"><h2 className="text-lg font-semibold">Planilhas e publicação</h2>
                <p className="text-sm text-on-surface-variant">Envie planilhas, confira as linhas rejeitadas e solicite a publicação dos indicadores.</p>
                <p className="pt-1 text-xs font-semibold uppercase tracking-wide text-primary">Abrir</p>
              </div>
            </div>
          </Link>
        </li>
        <li>
          <Link
            href="/admin/relatorios"
            className="block h-full rounded-xl border border-outline-variant bg-white p-5 transition-colors hover:border-primary hover:bg-surface-low"
          >
            <div className="flex items-start gap-3">
              <FileText aria-hidden className="mt-0.5 size-6 shrink-0 text-secondary" />
              <div className="space-y-1">
                <h2 className="text-lg font-semibold">Relatórios em PDF</h2>
                <p className="text-sm text-on-surface-variant">
                  Envie a versão final de um relatório para publicação no portal.
                </p>
                <p className="pt-1 text-xs font-semibold uppercase tracking-wide text-primary">Abrir</p>
              </div>
            </div>
          </Link>
        </li>
        <li>
          <Link
            href="/admin/auditoria"
            className="block h-full rounded-xl border border-outline-variant bg-white p-5 transition-colors hover:border-primary hover:bg-surface-low"
          >
            <div className="flex items-start gap-3">
              <History aria-hidden className="mt-0.5 size-6 shrink-0 text-secondary" />
              <div className="space-y-1">
                <h2 className="text-lg font-semibold">Auditoria</h2>
                <p className="text-sm text-on-surface-variant">
                  Consulte quem recebeu e publicou cada planilha e relatório, e quando.
                </p>
                <p className="pt-1 text-xs font-semibold uppercase tracking-wide text-primary">Abrir</p>
              </div>
            </div>
          </Link>
        </li>
        <li>
          <Link
            href="/admin/execucoes"
            className="block h-full rounded-xl border border-outline-variant bg-white p-5 transition-colors hover:border-primary hover:bg-surface-low"
          >
            <div className="flex items-start gap-3">
              <Workflow aria-hidden className="mt-0.5 size-6 shrink-0 text-secondary" />
              <div className="space-y-1">
                <h2 className="text-lg font-semibold">Execuções do pipeline</h2>
                <p className="text-sm text-on-surface-variant">
                  Acompanhe o processamento dos dados e as linhas rejeitadas.
                </p>
                <p className="pt-1 text-xs font-semibold uppercase tracking-wide text-primary">Abrir</p>
              </div>
            </div>
          </Link>
        </li>
      </ul>
    </>
  );
}
