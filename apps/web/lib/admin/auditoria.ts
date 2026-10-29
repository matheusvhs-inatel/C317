import { ApiError } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { SessaoInvalida } from "@/lib/auth";

export type PaginaAuditoria = components["schemas"]["PaginaAuditoria"];
export type EventoAuditoria = components["schemas"]["EventoAuditoria"];
export type EntidadeAuditada = "upload" | "relatorio" | "versao";

/** Mesma assinatura de `AuthContext.buscarAdmin`: requisição autenticada em `/api/v1<caminho>`. */
type BuscarAdmin = <T>(caminho: string, init?: RequestInit) => Promise<T>;

export type AuditoriaApi = {
  listar: (filtro: { entidade?: EntidadeAuditada; deslocamento: number; limite: number }) => Promise<PaginaAuditoria>;
};

/** Adaptador do GET /admin/auditoria (#36). Recebe a função autenticada; nunca guarda o token. */
export function criarAuditoriaApi(buscarAdmin: BuscarAdmin): AuditoriaApi {
  return {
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
