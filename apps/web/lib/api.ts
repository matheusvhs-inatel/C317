/**
 * Cliente mínimo da API FastAPI (contrato em docs/arquitetura.md §7).
 * O front é genérico por indicador: nada aqui conhece um indicador específico.
 */
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

/** URL absoluta de um endpoint (para links de download, que o navegador abre direto). */
export function urlDaApi(path: string) {
  return `${API_URL}/api/v1${path}`;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type Params = Record<string, string | number | undefined | null>;

export async function apiGet<T>(path: string, params?: Params, init?: RequestInit): Promise<T> {
  const url = new URL(`${API_URL}/api/v1${path}`);
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
  }

  const response = await fetch(url, { ...init, headers: { Accept: "application/json", ...init?.headers } });
  if (!response.ok) {
    throw new ApiError(response.status, `Falha ao consultar ${path} (${response.status})`);
  }
  return (await response.json()) as T;
}
