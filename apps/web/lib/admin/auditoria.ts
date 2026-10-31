import { ApiError } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { SessaoInvalida } from "@/lib/auth";

export type PaginaAuditoria = components["schemas"]["PaginaAuditoria"];
export type EventoAuditoria = components["schemas"]["EventoAuditoria"];
export type EntidadeAuditada = "upload" | "relatorio" | "versao";

/** Mesma assinatura de `AuthContext.buscarAdmin`: requisição autenticada em `/api/v1<caminho>`. */
type BuscarAdmin = <T>(caminho: string, init?: RequestInit) => Promise<T>;

export type ResultadoPublicacao = components["schemas"]["ResultadoPublicacao"];

export type AuditoriaApi = {
  publicar: () => Promise<ResultadoPublicacao>;
  retirar: (entidade: "upload" | "relatorio", id: string) => Promise<ResultadoPublicacao>;
  listar: (filtro: { entidade?: EntidadeAuditada; deslocamento: number; limite: number }) => Promise<PaginaAuditoria>;
};

/** Adaptador do GET /admin/auditoria (#36). Recebe a função autenticada; nunca guarda o token. */
export function criarAuditoriaApi(buscarAdmin: BuscarAdmin): AuditoriaApi {
  async function alterar(caminho: string): Promise<ResultadoPublicacao> {
    try {
      return await buscarAdmin<ResultadoPublicacao>(caminho, { method: "POST" });
    } catch (falha) {
      if (falha instanceof ApiError && falha.status === 409) throw new Error("A retirada já foi solicitada ou há um processamento em andamento. Atualize a auditoria e confira Execuções.");
      if (falha instanceof ApiError && falha.status === 404) throw new Error("O conteúdo não foi encontrado. Atualize a auditoria.");
      throw new Error("Não foi possível confirmar a solicitação. Atualize a auditoria antes de tentar novamente.");
    }
  }
  return {
    publicar: () => alterar("/admin/auditoria/publicar"),
    retirar: (entidade, id) => alterar(`/admin/auditoria/${entidade}/${encodeURIComponent(id)}/retirar`),
    listar: async ({ entidade, deslocamento, limite }) => {
      const params = new URLSearchParams({ limite: String(limite), deslocamento: String(deslocamento) });
      if (entidade) params.set("entidade", entidade);
      try {
        return await buscarAdmin<PaginaAuditoria>(`/admin/auditoria?${params}`);
      } catch (falha) {
        if (falha instanceof SessaoInvalida) throw new Error("Sua sessão expirou. Entre novamente no painel.");
        if (falha instanceof ApiError && falha.status === 403) {
          throw new Error("Sua conta não tem permissão para consultar a auditoria.");
        }
        throw new Error("Não foi possível carregar a auditoria. Tente novamente.");
      }
    },
  };
}
