import { ApiError } from "@/lib/api";
import { SessaoInvalida } from "@/lib/auth";
import type { components } from "@/lib/api-schema";

export type TipoDado = components["schemas"]["UploadResumo"]["tipo_dado"];
export type Upload = components["schemas"]["UploadResumo"];
export type UploadRecebido = components["schemas"]["UploadRecebido"];
export type ValidacaoUpload = components["schemas"]["ValidacaoUpload"];
export type Publicacao = components["schemas"]["PublicacaoEnfileirada"];
type BuscarAdmin = <T>(caminho: string, init?: RequestInit) => Promise<T>;
export type UploadsApi = {
  listar: (signal?: AbortSignal) => Promise<Upload[]>;
  enviar: (tipo: TipoDado, arquivo: File) => Promise<UploadRecebido>;
  publicar: (id: number) => Promise<Publicacao>;
  validacao: (id: number) => Promise<ValidacaoUpload>;
  excluir: (id: number) => Promise<void>;
};

/** Usa a sessão do painel, inclusive a limpeza centralizada em 401. */
export function criarUploadsApi(buscarAdmin: BuscarAdmin): UploadsApi {
  async function request<T>(path: string, init?: RequestInit, erros?: Record<number, string>): Promise<T> {
    try { return await buscarAdmin<T>(path, init); }
    catch (erro) {
      if (erro instanceof DOMException && erro.name === "AbortError") throw erro;
      if (erro instanceof SessaoInvalida) throw new Error("Sua sessão expirou. Entre novamente no painel.");
      if (erro instanceof ApiError) {
        const mensagens: Record<number, string> = {
          403: "Sua conta não tem permissão para realizar esta operação.",
          409: "Este arquivo já foi enviado ou a publicação já está em andamento. Atualize a lista.",
          413: "O arquivo excede o tamanho permitido pelo servidor.",
          422: "A planilha não corresponde ao formato esperado. Confira o tipo e o modelo.",
          ...erros,
        };
        throw new ApiError(erro.status, mensagens[erro.status] ?? "O serviço está indisponível. Tente novamente.");
      }
      throw new Error("Não foi possível conectar ao servidor. Verifique sua conexão e tente novamente.");
    }
  }
  return {
    listar: (signal) => request<Upload[]>("/admin/uploads", { signal }),
    enviar: (tipo, arquivo) => {
      const body = new FormData();
      body.set("tipo_dado", tipo);
      body.set("arquivo", arquivo);
      return request<UploadRecebido>("/admin/uploads", { method: "POST", body });
    },
    publicar: (id) => request<Publicacao>(`/admin/uploads/${id}/publicar`, { method: "POST" }),
    validacao: (id) => request<ValidacaoUpload>(`/admin/uploads/${id}/validacao`),
    excluir: (id) => request<void>(`/admin/uploads/${id}`, { method: "DELETE" }, {
      404: "Este envio já foi removido. Atualize a lista.",
      409: "O upload já foi publicado ou está com o pipeline em andamento. Atualize a lista.",
      502: "Não foi possível remover a planilha do armazenamento. Tente novamente.",
    }),
  };
}
