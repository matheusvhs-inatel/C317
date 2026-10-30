/**
 * Execuções do pipeline (UC11, issues #33 e #34). Contrato real da API (PR #102):
 *
 *  GET /api/v1/admin/execucoes?status=&upload_id=&limite=20&offset=0
 *      -> lista direta (sem envelope), da mais recente para a mais antiga. `limite` vai de 1 a 100.
 *  GET /api/v1/admin/uploads/{upload_id}/validacao
 *      -> { upload_id, linhas_rejeitadas, rejeicoes: [{linha, motivo}] | null }
 *         As `rejeicoes` são uma amostra de até 200 linhas; `linhas_rejeitadas` é o total.
 *         `rejeicoes` é null em envios antigos, feitos antes de a API guardar o detalhe.
 *
 * Os dois exigem `Authorization: Bearer` de um usuário admin ou editor.
 */
export type StatusExecucao = "enfileirado" | "executando" | "sucesso" | "falha";

export type ExecucaoPipeline = {
  id: number;
  upload_id: number | null;
  run_id_gh: string | null;
  run_attempt: number;
  status: StatusExecucao;
  iniciado_em: string;
  finalizado_em: string | null;
  log_url: string | null;
  log_resumo: string | null;
  linhas_aceitas: number;
  linhas_rejeitadas: number;
  versao_publicada: string | null;
};

export type Rejeicao = {
  linha: number;
  motivo: string;
};

export type ValidacaoUpload = {
  upload_id: number;
  linhas_rejeitadas: number;
  rejeicoes: Rejeicao[] | null;
};

/**
 * O `limite` da API vai de 1 a 100 e o `offset` continua o histórico além disso.
 * Uma linha extra em cada resposta informa se há próxima página, sem impor teto ao histórico.
 */
export const TAMANHO_PAGINA = 20;

export const ROTULO_STATUS: Record<string, string> = {
  enfileirado: "Na fila",
  executando: "Em execução",
  sucesso: "Concluída",
  falha: "Falhou",
};

export function caminhoDaLista(offset: number) {
  return `/admin/execucoes?limite=${TAMANHO_PAGINA + 1}&offset=${offset}`;
}

export function caminhoDaValidacao(uploadId: number) {
  return `/admin/uploads/${uploadId}/validacao`;
}

/** A execução ainda pode mudar de estado: vale continuar consultando a API. */
export function emAndamento(execucao: Pick<ExecucaoPipeline, "status">) {
  return execucao.status === "enfileirado" || execucao.status === "executando";
}

/** A API devolve uma lista direta já ordenada; a ordenação aqui só garante a ordem se isso mudar. */
export function normalizarLista(resposta: unknown): ExecucaoPipeline[] {
  if (!Array.isArray(resposta)) return [];
  return (resposta as ExecucaoPipeline[])
    .filter((e) => e && typeof e.id === "number")
    .sort((a, b) => new Date(b.iniciado_em).getTime() - new Date(a.iniciado_em).getTime() || b.id - a.id);
}

/** Devolve a página pedida e se a linha extra indica mais histórico além dela. */
export function normalizarPagina(resposta: unknown): { execucoes: ExecucaoPipeline[]; temMais: boolean } {
  const lista = normalizarLista(resposta);
  return { execucoes: lista.slice(0, TAMANHO_PAGINA), temMais: lista.length > TAMANHO_PAGINA };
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
