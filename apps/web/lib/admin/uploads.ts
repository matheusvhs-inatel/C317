import { urlDaApi } from "@/lib/api";
import type { Upload, UploadsApi } from "@/components/admin/Uploads";

/** Integração com #28/#29: getToken lê a sessão em memória do painel, nunca secrets de servidor. */
export function criarUploadsApi(getToken: () => string | null): UploadsApi {
  async function request(path: string, init: RequestInit = {}) {
    const token = getToken();
    if (!token) throw new Error("Sua sessão expirou. Entre novamente no painel.");
    const response = await fetch(urlDaApi(path), { ...init, cache: "no-store", headers: { Authorization: `Bearer ${token}` } });
    if (response.status === 401 || response.status === 403) throw new Error("Sua sessão expirou ou não tem permissão. Entre novamente no painel.");
    if (response.status === 409) throw new Error("Este arquivo já foi enviado ou a publicação já está em andamento. Atualize a lista.");
    if (response.status === 413) throw new Error("O arquivo excede o tamanho permitido pelo servidor.");
    if (!response.ok) throw new Error(response.status === 422 ? "A planilha não corresponde ao formato esperado. Confira o tipo e o modelo." : "O serviço está indisponível. Tente novamente.");
    return response;
  }
  return {
    listar: async (signal) => (await request("/admin/uploads", { signal })).json() as Promise<Upload[]>,
    enviar: async (tipo, arquivo) => {
      const body = new FormData(); body.set("tipo_dado", tipo); body.set("arquivo", arquivo);
      return (await request("/admin/uploads", { method: "POST", body })).json() as Promise<Upload>;
    },
    publicar: async (id) => { await request(`/admin/uploads/${id}/publicar`, { method: "POST" }); },
  };
}
