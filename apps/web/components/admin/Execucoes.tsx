"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Clock, ExternalLink, Loader2, RefreshCw, XCircle } from "lucide-react";
import { ApiError } from "@/lib/api";
import { SessaoInvalida } from "@/lib/auth";
import { useAuth } from "@/lib/AuthContext";
import {
  ROTULO_STATUS,
  TAMANHO_PAGINA,
  caminhoDaLista,
  caminhoDaValidacao,
  emAndamento,
  formatarDataHora,
  formatarDuracao,
  linkSeguro,
  normalizarPagina,
  type ExecucaoPipeline,
  type ValidacaoUpload,
} from "@/lib/execucoes";
import { Carregando, Erro, Vazio } from "@/components/dashboard/Estados";

/** Intervalo da atualização automática, usada só enquanto houver execução em andamento. */
const INTERVALO_MS = 5000;

type Estado =
  | { status: "carregando" }
  | { status: "ok"; execucoes: ExecucaoPipeline[]; temMais: boolean; atualizadoEm: Date }
  | { status: "indisponivel" }
  | { status: "sem_permissao" }
  | { status: "erro" };

type EstadoValidacao =
  | { status: "carregando" }
  | { status: "ok"; validacao: ValidacaoUpload }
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

function plural(n: number, singular: string, pluralTexto: string) {
  return `${n} ${n === 1 ? singular : pluralTexto}`;
}

/** A amostra do recebimento não representa a quarentena desta execução. */
function DetalheDaFalha({ execucao }: { execucao: ExecucaoPipeline }) {
  const { buscarAdmin } = useAuth();
  const [validacao, setValidacao] = useState<EstadoValidacao | null>(null);
  const uploadId = execucao.upload_id;
  const link = linkSeguro(execucao.log_url);

  const carregar = useCallback(async () => {
    if (uploadId === null) return;
    setValidacao({ status: "carregando" });
    try {
      const resposta = await buscarAdmin<ValidacaoUpload>(caminhoDaValidacao(uploadId));
      setValidacao({ status: "ok", validacao: resposta });
    } catch (erro) {
      if (erro instanceof SessaoInvalida) return; // a guarda de rota leva ao login
      setValidacao({ status: "erro" });
    }
  }, [buscarAdmin, uploadId]);

  const aoAbrir = (e: React.SyntheticEvent<HTMLDetailsElement>) => {
    if (e.currentTarget.open && validacao === null) void carregar();
  };

  const rejeicoes = validacao?.status === "ok" ? validacao.validacao.rejeicoes : null;
  const total = validacao?.status === "ok" ? validacao.validacao.linhas_rejeitadas : 0;

  return (
    <details onToggle={aoAbrir} className="rounded-lg border border-error/30 bg-error-container/30">
      <summary className="flex min-h-11 cursor-pointer items-center gap-2 px-3 text-sm font-semibold text-error">
        <AlertTriangle aria-hidden className="size-4" />
        Detalhe da falha · {plural(execucao.linhas_rejeitadas, "linha rejeitada", "linhas rejeitadas")}
      </summary>
      <div className="space-y-3 border-t border-error/20 p-3 text-sm">
        {execucao.log_resumo ? (
          <p className="whitespace-pre-wrap text-on-surface">{execucao.log_resumo}</p>
        ) : (
          <p className="text-on-surface-variant">O pipeline não registrou um resumo desta falha.</p>
        )}

        <p className="text-on-surface-variant">
          As contagens da execução abrangem todos os arquivos processados. As rejeições do pipeline ficam no arquivo
          {" "}<code>quarentena.csv</code> do artefato desta execução no GitHub, quando disponível.
          Os artefatos são mantidos por 30 dias.
        </p>
        {link ? (
          <a href={link} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-2 font-semibold text-primary">
            Ver artefatos e logs desta execução no GitHub <ExternalLink aria-hidden className="size-4" />
            <span className="sr-only">(abre em nova aba)</span>
          </a>
        ) : (
          <p className="text-on-surface-variant">O link desta execução no GitHub não está disponível.</p>
        )}

        {uploadId !== null ? (
          <div className="space-y-3 border-t border-error/20 pt-3">
            <h4 className="font-semibold">Validação no recebimento do upload #{uploadId}</h4>
            <p className="text-on-surface-variant">
              Esta amostra se refere apenas ao recebimento do arquivo de origem, não às rejeições desta execução do pipeline.
            </p>
            {validacao === null || validacao.status === "carregando" ? (
              <p role="status" className="text-on-surface-variant">Carregando a validação do recebimento…</p>
            ) : validacao.status === "erro" ? (
              <div role="alert" className="flex flex-wrap items-center gap-3">
                <p className="text-on-surface">Não foi possível carregar a validação do recebimento.</p>
                <button
                  type="button"
                  onClick={() => void carregar()}
                  className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-4 font-semibold text-white"
                >
                  <RefreshCw aria-hidden className="size-4" /> Tentar novamente
                </button>
              </div>
            ) : rejeicoes === null ? (
              <p className="text-on-surface-variant">
                Este envio é anterior ao registro do detalhe, então só o total de linhas rejeitadas está disponível.
              </p>
            ) : rejeicoes.length === 0 ? (
              <p className="text-on-surface-variant">Nenhuma linha rejeitada foi registrada no recebimento deste arquivo.</p>
            ) : (
              <>
                <ul aria-label="Linhas rejeitadas no recebimento" className="max-h-64 space-y-1 overflow-auto rounded-md bg-white p-3">
                  {rejeicoes.map((r, i) => (
                    <li key={`${r.linha}-${i}`} className="flex gap-3">
                      <span className="w-16 shrink-0 font-semibold text-on-surface-variant">Linha {r.linha}</span>
                      <span>{r.motivo}</span>
                    </li>
                  ))}
                </ul>
                {total > rejeicoes.length ? (
                  <p className="text-xs text-on-surface-variant">
                    Mostrando as primeiras {rejeicoes.length} de {total} linhas rejeitadas no recebimento.
                  </p>
                ) : null}
                <p className="text-xs text-on-surface-variant">A linha 1 da planilha é o cabeçalho.</p>
              </>
            )}
          </div>
        ) : null}
      </div>
    </details>
  );
}

function CartaoExecucao({ execucao, agora }: { execucao: ExecucaoPipeline; agora: number }) {
  const link = linkSeguro(execucao.log_url);
  const origem = execucao.upload_id !== null ? `Upload #${execucao.upload_id}` : "Sem upload (execução manual)";

  return (
    <li className="space-y-4 rounded-xl border border-outline-variant bg-white p-4 md:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h3 className="text-lg font-semibold">Execução #{execucao.id}</h3>
          <SeloStatus status={execucao.status} />
          {execucao.run_attempt > 1 ? (
            <span className="text-xs font-semibold text-on-surface-variant">Tentativa {execucao.run_attempt}</span>
          ) : null}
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

      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-3 lg:grid-cols-6">
        <Dado rotulo="Início">{formatarDataHora(execucao.iniciado_em)}</Dado>
        <Dado rotulo="Fim">{execucao.finalizado_em ? formatarDataHora(execucao.finalizado_em) : "Em andamento"}</Dado>
        <Dado rotulo="Duração">{formatarDuracao(execucao.iniciado_em, execucao.finalizado_em, agora)}</Dado>
        <Dado rotulo="Upload de origem">{origem}</Dado>
        <Dado rotulo="Linhas">
          {execucao.linhas_aceitas} aceitas · {execucao.linhas_rejeitadas} rejeitadas
        </Dado>
        <Dado rotulo="Versão publicada">{execucao.versao_publicada ?? "—"}</Dado>
      </dl>

      {execucao.status === "falha" ? (
        <DetalheDaFalha execucao={execucao} />
      ) : execucao.log_resumo ? (
        <p className="whitespace-pre-wrap text-sm text-on-surface-variant">{execucao.log_resumo}</p>
      ) : null}
    </li>
  );
}

export function Execucoes() {
  const { buscarAdmin } = useAuth();
  const [estado, setEstado] = useState<Estado>({ status: "carregando" });
  const [offset, setOffset] = useState(0);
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
        const resposta = await buscarAdmin<unknown>(caminhoDaLista(offset), { signal: atual.signal });
        if (atual.signal.aborted) return;
        setEstado({ status: "ok", ...normalizarPagina(resposta), atualizadoEm: new Date() });
        setAgora(Date.now());
      } catch (erro) {
        if (atual.signal.aborted || erro instanceof SessaoInvalida) return; // a guarda de rota leva ao login
        if (erro instanceof ApiError && erro.status === 403) {
          setEstado({ status: "sem_permissao" });
        } else if (erro instanceof ApiError && (erro.status === 404 || erro.status === 405 || erro.status === 501)) {
          setEstado({ status: "indisponivel" });
        } else {
          // Numa atualização automática que falha, mantém a lista que já está na tela.
          setEstado((anterior) => (anterior.status === "ok" ? anterior : { status: "erro" }));
        }
      } finally {
        if (!atual.signal.aborted) setAtualizando(false);
      }
    },
    [buscarAdmin, offset],
  );

  // Cada mudança de página recarrega a lista; um pedido novo cancela o anterior.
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

  const temProxima = estado.status === "ok" && estado.temMais;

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
      ) : estado.status === "sem_permissao" ? (
        <Vazio>Seu usuário não tem permissão para ver as execuções do pipeline. Fale com a administração do painel.</Vazio>
      ) : estado.status === "indisponivel" ? (
        <Vazio>
          A lista de execuções não está disponível nesta versão da API (<code>GET /api/v1/admin/execucoes</code>).
          Confira se a API em uso está atualizada.
        </Vazio>
      ) : estado.execucoes.length === 0 ? (
        <Vazio>
          {offset === 0
            ? "Nenhuma execução do pipeline registrada até agora. Elas aparecem aqui depois da primeira publicação."
            : "Nenhuma execução nesta página. Volte à página anterior ou atualize a lista."}
        </Vazio>
      ) : (
        <>
          <ul className="space-y-3">
            {estado.execucoes.map((e) => (
              <CartaoExecucao key={e.id} execucao={e} agora={agora} />
            ))}
          </ul>
        </>
      )}

      {offset > 0 || temProxima ? (
        <nav aria-label="Paginação das execuções" className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => setOffset((anterior) => Math.max(0, anterior - TAMANHO_PAGINA))}
            disabled={offset === 0 || atualizando}
            className="min-h-11 rounded-lg border border-outline-variant bg-white px-4 text-sm font-semibold text-primary disabled:opacity-60"
          >
            Execuções mais recentes
          </button>
          <span className="text-sm text-on-surface-variant">Página {offset / TAMANHO_PAGINA + 1}</span>
          <button
            type="button"
            onClick={() => setOffset((anterior) => anterior + TAMANHO_PAGINA)}
            disabled={!temProxima || atualizando}
            className="min-h-11 rounded-lg border border-outline-variant bg-white px-4 text-sm font-semibold text-primary disabled:opacity-60"
          >
            Execuções mais antigas
          </button>
        </nav>
      ) : null}
    </section>
  );
}
