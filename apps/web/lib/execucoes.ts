/**
 * Execuções do pipeline (UC11, issue #34). O endpoint `GET /api/v1/admin/execucoes` pertence à issue #33.
 *
 * Contrato ESPERADO pelo front, a confirmar com quem implementar a #33. Os campos obrigatórios espelham
 * a tabela `app.execucao_pipeline` (docs/modelo-dados.md). Os opcionais cobrem os critérios da #33/#34
 * ("linhas e log resumido", "detalhe da falha com linhas rejeitadas") e podem ser renomeados aqui sem
 * tocar na tela: toda a leitura da resposta passa por `normalizarLista`.
 */
export type StatusExecucao = "enfileirado" | "executando" | "sucesso" | "falha";

export type LinhaRejeitada = {
  linha?: number | null;
  motivo: string;
};

export type Execucao = {
  id: number;
  upload_id: number | null;
  run_id_gh: string | null;
  status: StatusExecucao | string;
  iniciado_em: string;
  finalizado_em: string | null;
  log_url: string | null;
  versao_publicada: string | null;
  /** Opcionais (a definir na #33). */
  upload_arquivo?: string | null;
  mensagem?: string | null;
  linhas_rejeitadas?: number | null;
  erros?: LinhaRejeitada[] | null;
};

export const ROTULO_STATUS: Record<string, string> = {
  enfileirado: "Na fila",
  executando: "Em execução",
  sucesso: "Concluída",
  falha: "Falhou",
};

/** A execução ainda pode mudar de estado: vale continuar consultando a API. */
export function emAndamento(execucao: Pick<Execucao, "status">) {
  return execucao.status === "enfileirado" || execucao.status === "executando";
}

/** Aceita uma lista direta ou um envelope `{ itens | items | execucoes }` e ordena da mais recente para a mais antiga. */
export function normalizarLista(resposta: unknown): Execucao[] {
  let bruto: unknown = resposta;
  if (bruto && typeof bruto === "object" && !Array.isArray(bruto)) {
    const envelope = bruto as Record<string, unknown>;
    bruto = envelope.itens ?? envelope.items ?? envelope.execucoes ?? [];
  }
  if (!Array.isArray(bruto)) return [];
  return (bruto as Execucao[])
    .filter((e) => e && typeof e.id === "number")
    .sort((a, b) => new Date(b.iniciado_em).getTime() - new Date(a.iniciado_em).getTime());
}

const dataHora = new Intl.DateTimeFormat("pt-BR", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "America/Sao_Paulo",
});

export function formatarDataHora(iso: string | null | undefined) {
  if (!iso) return "—";
  const data = new Date(iso);
  return Number.isNaN(data.getTime()) ? "—" : dataHora.format(data).replace(",", " às");
}

/** "2 min 05 s", "45 s" ou "1 h 03 min". Sem data final, conta até `agora` (execução em andamento). */
export function formatarDuracao(inicio: string, fim: string | null, agora = Date.now()) {
  const comeco = new Date(inicio).getTime();
  const termino = fim ? new Date(fim).getTime() : agora;
  if (Number.isNaN(comeco) || Number.isNaN(termino) || termino < comeco) return "—";
  const total = Math.round((termino - comeco) / 1000);
  const horas = Math.floor(total / 3600);
  const minutos = Math.floor((total % 3600) / 60);
  const segundos = total % 60;
  if (horas > 0) return `${horas} h ${String(minutos).padStart(2, "0")} min`;
  if (minutos > 0) return `${minutos} min ${String(segundos).padStart(2, "0")} s`;
  return `${segundos} s`;
}

/** Só aceita link http(s) vindo da API, para nunca renderizar `javascript:` num `href`. */
export function linkSeguro(url: string | null | undefined) {
  if (!url) return null;
  try {
    const { protocol } = new URL(url);
    return protocol === "https:" || protocol === "http:" ? url : null;
  } catch {
    return null;
  }
}
