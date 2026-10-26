/**
 * Cliente da API FastAPI, tipado a partir do contrato OpenAPI (`apps/api/openapi.json`).
 * Os tipos em `api-schema.d.ts` são gerados por `npm run api:tipos`; não edite à mão.
 * O front é genérico por indicador: nada aqui conhece um indicador específico.
 */
import type { paths } from "@/lib/api-schema";

const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
const PREFIXO = "/api/v1";

type RespostaJson = { get: { responses: { 200: { content: { "application/json": unknown } } } } };

/**
 * Rotas GET da API pública que respondem JSON, sem o prefixo `/api/v1` (ex.: "/series").
 * O download de PDF responde com redirecionamento e por isso fica de fora: use `urlDaApi`.
 */
export type RotaJson = {
  [P in keyof paths]: P extends `${typeof PREFIXO}${infer R}` ? (paths[P] extends RespostaJson ? R : never) : never;
}[keyof paths];

type OperacaoGet<R extends RotaJson> = paths[`${typeof PREFIXO}${R}`]["get"];

/** Corpo da resposta 200 de uma rota, como declarado no contrato. */
export type RespostaDe<R extends RotaJson> = OperacaoGet<R>["responses"][200]["content"]["application/json"];

/** Parâmetros de query aceitos por uma rota (`never` quando ela não aceita nenhum). */
export type ConsultaDe<R extends RotaJson> = NonNullable<OperacaoGet<R>["parameters"]["query"]>;

/** URL absoluta de um endpoint (para links de download, que o navegador abre direto). */
export function urlDaApi(path: string) {
  return `${API_URL}${PREFIXO}${path}`;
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

export async function apiGet<R extends RotaJson>(
  rota: R,
  params?: ConsultaDe<R>,
  init?: RequestInit,
): Promise<RespostaDe<R>> {
  const url = new URL(urlDaApi(rota));
  for (const [key, value] of Object.entries((params ?? {}) as Record<string, unknown>)) {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
  }

  const response = await fetch(url, { ...init, headers: { Accept: "application/json", ...init?.headers } });
  if (!response.ok) {
    throw new ApiError(response.status, `Falha ao consultar ${rota} (${response.status})`);
  }
  return (await response.json()) as RespostaDe<R>;
}
