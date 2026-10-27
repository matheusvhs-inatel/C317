"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Clock, ExternalLink, Loader2, RefreshCw, XCircle } from "lucide-react";
import { ApiError } from "@/lib/api";
import { SessaoInvalida } from "@/lib/auth";
import { useAuth } from "@/lib/AuthContext";
import {
  ROTULO_STATUS,
  emAndamento,
  formatarDataHora,
  formatarDuracao,
  linkSeguro,
  normalizarLista,
  type Execucao,
} from "@/lib/execucoes";
import { Carregando, Erro, Vazio } from "@/components/dashboard/Estados";

/** Intervalo da atualização automática, usada só enquanto houver execução em andamento. */
const INTERVALO_MS = 5000;

type Estado =
  | { status: "carregando" }
  | { status: "ok"; execucoes: Execucao[]; atualizadoEm: Date }
  | { status: "indisponivel" }
  | { status: "erro" };

const ESTILO_STATUS: Record<string, { classe: string; Icone: typeof Clock }> = {
  enfileirado: { classe: "bg-surface-container text-on-surface-variant", Icone: Clock },
  executando: { classe: "bg-secondary/10 text-secondary", Icone: Loader2 },
  sucesso: { classe: "bg-emerald-50 text-emerald-800", Icone: CheckCircle2 },
  falha: { classe: "bg-error-container text-error", Icone: XCircle },
};

function SeloStatus({ status }: { status: string }) {
  const { classe, Icone } = ESTILO_STATUS[status] ?? ESTILO_STATUS.enfileirado;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-semibold ${classe}`}>
      <Icone aria-hidden className={`size-4 ${status === "executando" ? "animate-spin" : ""}`} />
      {ROTULO_STATUS[status] ?? status}
    </span>
  );
}

function Dado({ rotulo, children }: { rotulo: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-semibold text-on-surface-variant">{rotulo}</dt>
      <dd className="text-sm text-on-surface">{children}</dd>
    </div>
  );
}

function DetalheDaFalha({ execucao }: { execucao: Execucao }) {
  const erros = execucao.erros ?? [];
  const total = execucao.linhas_rejeitadas ?? (erros.length > 0 ? erros.length : null);
  return (
    <details className="group rounded-lg border border-error/30 bg-error-container/30">
      <summary className="flex min-h-11 cursor-pointer items-center gap-2 px-3 text-sm font-semibold text-error">
        <AlertTriangle aria-hidden className="size-4" />
        Detalhe da falha
        {total !== null ? ` · ${total} ${total === 1 ? "linha rejeitada" : "linhas rejeitadas"}` : ""}
      </summary>
      <div className="space-y-3 border-t border-error/20 p-3 text-sm">
        {execucao.mensagem ? <p className="whitespace-pre-wrap text-on-surface">{execucao.mensagem}</p> : null}
        {erros.length > 0 ? (
          <ul className="max-h-64 space-y-1 overflow-auto rounded-md bg-white p-3">
            {erros.map((e, i) => (
              <li key={i} className="flex gap-3">
                <span className="w-16 shrink-0 font-semibold text-on-surface-variant">
                  {e.linha ? `Linha ${e.linha}` : "—"}
                </span>
                <span>{e.motivo}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-on-surface-variant">
            {execucao.mensagem
              ? "A API ainda não informa o detalhe linha a linha."
              : "A API ainda não informa o motivo nem as linhas rejeitadas desta execução."}
          </p>
        )}
      </div>
    </details>
  );
}

function CartaoExecucao({ execucao, agora }: { execucao: Execucao; agora: number }) {
  const link = linkSeguro(execucao.log_url);
  const origem = execucao.upload_arquivo
    ? execucao.upload_arquivo
    : execucao.upload_id !== null
      ? `Upload #${execucao.upload_id}`
      : "Sem upload (execução manual)";

  return (
    <li className="space-y-4 rounded-xl border border-outline-variant bg-white p-4 md:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h3 className="text-lg font-semibold">Execução #{execucao.id}</h3>
          <SeloStatus status={execucao.status} />
        </div>
        {link ? (
          <a
            href={link}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-11 items-center gap-1.5 rounded-lg border border-outline-variant px-3 text-sm font-semibold text-primary"
          >
            Ver run no GitHub
            <ExternalLink aria-hidden className="size-4" />
            <span className="sr-only">(abre em nova aba)</span>
          </a>
        ) : null}
      </div>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-5">
        <Dado rotulo="Início">{formatarDataHora(execucao.iniciado_em)}</Dado>
        <Dado rotulo="Fim">{execucao.finalizado_em ? formatarDataHora(execucao.finalizado_em) : "Em andamento"}</Dado>
        <Dado rotulo="Duração">{formatarDuracao(execucao.iniciado_em, execucao.finalizado_em, agora)}</Dado>
        <Dado rotulo="Upload de origem">{origem}</Dado>
        <Dado rotulo="Versão publicada">{execucao.versao_publicada ?? "—"}</Dado>
      </dl>

      {execucao.status === "falha" ? <DetalheDaFalha execucao={execucao} /> : null}
    </li>
  );
}

export function Execucoes() {
  const { buscarAdmin } = useAuth();
  const [estado, setEstado] = useState<Estado>({ status: "carregando" });
  const [agora, setAgora] = useState(() => Date.now());
  const [atualizando, setAtualizando] = useState(false);
  const controlador = useRef<AbortController | null>(null);

  const carregar = useCallback(
    async (primeira = false) => {
      controlador.current?.abort();
      const atual = new AbortController();
      controlador.current = atual;
      if (primeira) setEstado({ status: "carregando" });
      setAtualizando(true);
      try {
        const resposta = await buscarAdmin<unknown>("/admin/execucoes", { signal: atual.signal });
        setEstado({ status: "ok", execucoes: normalizarLista(resposta), atualizadoEm: new Date() });
        setAgora(Date.now());
      } catch (erro) {
        if (atual.signal.aborted || erro instanceof SessaoInvalida) return; // a guarda de rota leva ao login
        if (erro instanceof ApiError && (erro.status === 404 || erro.status === 405 || erro.status === 501)) {
          setEstado({ status: "indisponivel" });
        } else {
          // Numa atualização automática que falha, mantém a lista que já está na tela.
          setEstado((anterior) => (anterior.status === "ok" ? anterior : { status: "erro" }));
        }
      } finally {
        if (!atual.signal.aborted) setAtualizando(false);
      }
    },
    [buscarAdmin],
  );

  useEffect(() => {
    void carregar(true);
    return () => controlador.current?.abort();
  }, [carregar]);

  const temAndamento = estado.status === "ok" && estado.execucoes.some(emAndamento);

  // Atualização periódica só enquanto houver execução em andamento e a aba estiver visível.
  useEffect(() => {
    if (!temAndamento) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") void carregar();
    }, INTERVALO_MS);
    return () => window.clearInterval(id);
  }, [temAndamento, carregar]);

  // Mantém a duração das execuções em andamento correndo entre uma consulta e outra.
  useEffect(() => {
    if (!temAndamento) return;
    const id = window.setInterval(() => setAgora(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [temAndamento]);

  return (
    <section aria-label="Execuções do pipeline" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-on-surface-variant" aria-live="polite">
          {estado.status === "ok"
            ? `Atualizado às ${estado.atualizadoEm.toLocaleTimeString("pt-BR", { timeZone: "America/Sao_Paulo" })}${
                temAndamento ? " · atualizando automaticamente a cada 5 s" : ""
              }`
            : " "}
        </p>
        <button
          type="button"
          onClick={() => void carregar()}
          disabled={atualizando}
          className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-outline-variant bg-white px-4 text-sm font-semibold text-primary disabled:opacity-60"
        >
          <RefreshCw aria-hidden className={`size-4 ${atualizando ? "animate-spin" : ""}`} />
          Atualizar
        </button>
      </div>

      {estado.status === "carregando" ? (
        <div className="space-y-3">
          <Carregando rotulo="Carregando execuções" className="h-36" />
          <Carregando rotulo="" className="h-36" />
        </div>
      ) : estado.status === "erro" ? (
        <Erro
          mensagem="Não foi possível carregar as execuções. Verifique sua conexão e tente novamente."
          aoTentarNovamente={() => void carregar(true)}
        />
      ) : estado.status === "indisponivel" ? (
        <Vazio>
          A lista de execuções ainda não está disponível na API (endpoint <code>GET /api/v1/admin/execucoes</code>,
          issue #33). Assim que ele for publicado, as execuções aparecem aqui sem nenhuma alteração.
        </Vazio>
      ) : estado.execucoes.length === 0 ? (
        <Vazio>Nenhuma execução do pipeline registrada até agora. Elas aparecem aqui depois da primeira publicação.</Vazio>
      ) : (
        <ul className="space-y-3">
          {estado.execucoes.map((e) => (
            <CartaoExecucao key={e.id} execucao={e} agora={agora} />
          ))}
        </ul>
      )}
    </section>
  );
}
