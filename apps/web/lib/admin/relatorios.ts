import { urlDaApi } from "@/lib/api";
import type { RelatoriosAdminApi } from "@/components/admin/PublicarRelatorio";

/** Contrato proposto para a rota autenticada da #35, sem persistir token ou usar service_role. */
export function criarRelatoriosAdminApi(getToken: () => string | null): RelatoriosAdminApi {
  return { enviar: async (dados) => {
    const token = getToken();
    if (!token) throw new Error("Sua sessão expirou. Entre novamente no painel.");
    const body = new FormData();
    body.set("numero", String(dados.numero)); body.set("ano", String(dados.ano));
    body.set("titulo", dados.titulo); body.set("resumo", dados.resumo);
    body.set("tags", JSON.stringify(dados.tags)); body.set("arquivo", dados.arquivo);
    const r = await fetch(urlDaApi("/admin/relatorios"), { method: "POST", body, cache: "no-store", headers: { Authorization: `Bearer ${token}` } });
    if (r.status === 401 || r.status === 403) throw new Error("Sua sessão expirou ou não tem permissão. Entre novamente no painel.");
    if (r.status === 409) throw new Error("Já existe um relatório com esse número e ano. Confira os metadados antes de reenviar.");
    if (r.status === 413) throw new Error("O PDF excede o tamanho permitido pelo servidor.");
    if (r.status === 422 || r.status === 415) throw new Error("O arquivo ou os metadados não foram aceitos. Confira o PDF, o número e o ano.");
    if (!r.ok) throw new Error("Não foi possível enviar o relatório. O serviço está indisponível; tente novamente.");
    return r.json() as Promise<{ id: number }>;
  } };
}
