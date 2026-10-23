"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, Eye, EyeOff, Info, ShieldCheck, TriangleAlert, X } from "lucide-react";
import { useAuth } from "@/lib/AuthContext";
import { ErroLogin } from "@/lib/auth";

const campo =
  "min-h-12 w-full rounded-lg border border-outline bg-white px-3 text-base text-on-surface placeholder:text-outline";

export function FormularioLogin() {
  const { status, entrarComSenha } = useAuth();
  const router = useRouter();
  const parametros = useSearchParams();
  const [avisoAberto, setAvisoAberto] = useState(parametros.get("motivo") === "expirada");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [mostrarSenha, setMostrarSenha] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const senhaRef = useRef<HTMLInputElement>(null);

  // Quem já tem sessão válida vai direto para o painel.
  useEffect(() => {
    if (status === "autenticado") router.replace("/admin");
  }, [status, router]);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (enviando) return;
    setErro(null);
    setEnviando(true);
    try {
      await entrarComSenha(email.trim(), senha);
      // O redirecionamento acontece no efeito acima, quando o estado vira "autenticado".
    } catch (falha) {
      setErro(falha instanceof ErroLogin ? falha.message : "Não foi possível entrar agora. Tente novamente em instantes.");
      if (falha instanceof ErroLogin && falha.tipo === "credenciais") {
        setSenha("");
        senhaRef.current?.focus();
      }
      setEnviando(false);
    }
  }

  return (
    <div className="bg-brand-gradient flex min-h-dvh items-center justify-center px-4 py-8">
      <div className="w-full max-w-md space-y-4">
        <div className="rounded-2xl bg-white p-6 shadow-xl md:p-8">
          <div className="mb-6 flex items-center gap-3">
            <span className="grid size-12 place-items-center rounded-xl bg-brand-gradient text-white">
              <ShieldCheck aria-hidden className="size-6" />
            </span>
            <div className="leading-tight">
              <p className="text-xs font-semibold uppercase tracking-wide text-secondary">Painel administrativo</p>
              <h1 className="text-2xl font-bold tracking-tight">Acessar o sistema</h1>
            </div>
          </div>

          {avisoAberto ? (
            <div role="status" className="mb-4 flex items-start gap-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
              <TriangleAlert aria-hidden className="mt-0.5 size-5 shrink-0" />
              <p className="flex-1">
                <strong className="font-semibold">Sessão expirada.</strong> Faça login novamente para continuar.
              </p>
              <button
                type="button"
                onClick={() => setAvisoAberto(false)}
                aria-label="Fechar aviso"
                className="-m-2 grid size-11 shrink-0 place-items-center rounded-lg"
              >
                <X aria-hidden className="size-4" />
              </button>
            </div>
          ) : null}

          <form onSubmit={enviar} noValidate className="space-y-4">
            <label className="block space-y-1.5 text-sm font-semibold">
              E-mail institucional
              <input
                type="email"
                name="email"
                autoComplete="username"
                inputMode="email"
                required
                placeholder="nome@exemplo.org"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                aria-describedby={erro ? "erro-login" : undefined}
                className={`${campo} font-normal`}
              />
            </label>

            <div className="space-y-1.5">
              <label htmlFor="senha" className="block text-sm font-semibold">
                Senha
              </label>
              <div className="relative">
                <input
                  id="senha"
                  ref={senhaRef}
                  type={mostrarSenha ? "text" : "password"}
                  name="senha"
                  autoComplete="current-password"
                  required
                  value={senha}
                  onChange={(e) => setSenha(e.target.value)}
                  aria-describedby={erro ? "erro-login" : undefined}
                  className={`${campo} pr-12`}
                />
                <button
                  type="button"
                  onClick={() => setMostrarSenha((v) => !v)}
                  aria-pressed={mostrarSenha}
                  aria-label={mostrarSenha ? "Ocultar senha" : "Mostrar senha"}
                  className="absolute inset-y-0 right-0 grid w-12 place-items-center text-on-surface-variant"
                >
                  {mostrarSenha ? <EyeOff aria-hidden className="size-5" /> : <Eye aria-hidden className="size-5" />}
                </button>
              </div>
            </div>

            {erro ? (
              <p id="erro-login" role="alert" className="rounded-lg border border-error/30 bg-error-container/50 p-3 text-sm text-on-surface">
                {erro}
              </p>
            ) : null}

            <button
              type="submit"
              disabled={enviando || !email || !senha}
              className="min-h-12 w-full rounded-lg bg-primary px-4 text-base font-semibold text-white disabled:opacity-60"
            >
              {enviando ? "Entrando…" : "Entrar no sistema"}
            </button>
          </form>

          <p className="mt-5 flex gap-2 text-xs text-on-surface-variant">
            <Info aria-hidden className="mt-0.5 size-4 shrink-0" />
            O cadastro de novos usuários é feito pela administração municipal.
          </p>
        </div>

        <Link href="/" className="mx-auto flex min-h-11 w-fit items-center gap-2 rounded-lg px-3 text-sm font-semibold text-white">
          <ArrowLeft aria-hidden className="size-4" />
          Voltar ao portal público
        </Link>
      </div>
    </div>
  );
}
