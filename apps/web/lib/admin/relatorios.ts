import { ApiError } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { SessaoInvalida } from "@/lib/auth";
import type { DadosRelatorio, RelatoriosAdminApi } from "@/components/admin/PublicarRelatorio";

type RelatorioRecebido = components["schemas"]["RelatorioRecebido"];

/** Mesma assinatura de `AuthContext.buscarAdmin`: requisição autenticada em `/api/v1<caminho>`. */
type BuscarAdmin = (caminho: string, init?: RequestInit) => Promise<RelatorioRecebido>;

const MENSAGENS: Record<number, string> = {
  403: "Sua conta não tem permissão para publicar relatórios. Fale com um administrador.",
  409: "Já existe um relatório com esse número e ano. Confira os metadados antes de reenviar.",
  413: "O PDF excede o tamanho permitido pelo servidor.",
  415: "O arquivo não é um PDF válido, está vazio ou protegido por senha.",
  422: "Os metadados não foram aceitos. Confira número, ano, título e temas.",
};

/**
 * Adaptador do contrato real da #35 (POST /admin/relatorios, multipart).
 * Recebe a função autenticada do `AuthContext` — nunca guarda nem lê o token aqui.
 */
export function criarRelatoriosAdminApi(buscarAdmin: BuscarAdmin): RelatoriosAdminApi {
  return {
    enviar: async (dados: DadosRelatorio) => {
      const body = new FormData();
      body.set("numero", String(dados.numero));
      body.set("ano", String(dados.ano));
      body.set("titulo", dados.titulo);
      body.set("resumo", dados.resumo);
      body.set("tags", JSON.stringify(dados.tags));
      body.set("arquivo", dados.arquivo);
      try {
        return await buscarAdmin("/admin/relatorios", { method: "POST", body });
      } catch (falha) {
        if (falha instanceof SessaoInvalida) {
          throw new Error("Sua sessão expirou. Entre novamente no painel.");
        }
        if (falha instanceof ApiError) {
          throw new Error(
            MENSAGENS[falha.status] ??
              "Não foi possível enviar o relatório. O serviço está indisponível; tente novamente.",
          );
        }
        throw new Error("Não foi possível conectar ao servidor. Verifique sua conexão e tente novamente.");
      }
    },
  };
}
