"use client";

import Link from "next/link";
import { ArrowRight, FileUp, Workflow } from "lucide-react";
import { PageHeading } from "@/components/PageHeading";
import { useAuth } from "@/lib/AuthContext";

const ROTULO_PAPEL = { admin: "administrador", editor: "editor" } as const;

const SECOES = [
  { titulo: "Uploads e publicação", texto: "Envie planilhas, acompanhe a validação e publique os dados.", Icone: FileUp, href: null },
  {
    titulo: "Execuções do pipeline",
    texto: "Acompanhe o processamento dos dados e as linhas rejeitadas.",
    Icone: Workflow,
    href: "/admin/execucoes",
  },
];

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
        {SECOES.map(({ titulo, texto, Icone, href }) => (
          <li
            key={titulo}
            className={`rounded-xl border bg-white p-5 ${href ? "border-outline-variant" : "border-dashed border-outline-variant"}`}
          >
            <div className="flex items-start gap-3">
              <Icone aria-hidden className="mt-0.5 size-6 shrink-0 text-secondary" />
              <div className="space-y-1">
                <h2 className="text-lg font-semibold">{titulo}</h2>
                <p className="text-sm text-on-surface-variant">{texto}</p>
                {href ? (
                  <Link href={href} className="inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-primary">
                    Abrir
                    <ArrowRight aria-hidden className="size-4" />
                    <span className="sr-only"> {titulo}</span>
                  </Link>
                ) : (
                  <p className="pt-1 text-xs font-semibold uppercase tracking-wide text-on-surface-variant">Em breve</p>
                )}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}
