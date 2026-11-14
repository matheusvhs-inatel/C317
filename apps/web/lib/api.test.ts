import { afterEach, describe, expect, it, vi } from "vitest";

/** `API_URL` é lida quando o módulo carrega, então cada cenário recarrega o módulo com o ambiente desejado. */
async function carregarApi(base?: string) {
  vi.resetModules();
  vi.stubEnv("NEXT_PUBLIC_API_URL", base);
  return import("@/lib/api");
}

function respostaJson(corpo: unknown, status = 200) {
  return new Response(JSON.stringify(corpo), { status, headers: { "Content-Type": "application/json" } });
}

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("urlDaApi", () => {
  it("usa localhost:8000 quando não há NEXT_PUBLIC_API_URL e acrescenta o prefixo /api/v1", async () => {
    const { urlDaApi } = await carregarApi(undefined);
    expect(urlDaApi("/series")).toBe("http://localhost:8000/api/v1/series");
  });

  it("usa a URL configurada e descarta a barra final", async () => {
    const { urlDaApi } = await carregarApi("https://api.exemplo.org/");
    expect(urlDaApi("/relatorios/3/download")).toBe("https://api.exemplo.org/api/v1/relatorios/3/download");
  });
});

describe("ApiError", () => {
  it("é um Error com nome, mensagem e o status HTTP", async () => {
    const { ApiError } = await carregarApi(undefined);
    const erro = new ApiError(404, "não achou");
    expect(erro).toBeInstanceOf(Error);
    expect(erro.name).toBe("ApiError");
    expect(erro.status).toBe(404);
    expect(erro.message).toBe("não achou");
  });
});

describe("apiGet", () => {
  it("monta a query só com os parâmetros preenchidos", async () => {
    const fetchFalso = vi.fn().mockResolvedValue(respostaJson([]));
    vi.stubGlobal("fetch", fetchFalso);
    const { apiGet } = await carregarApi("http://api.teste");

    await apiGet("/series", { indicador: "ocupacao_media", de: undefined, ate: null, setor: "", extra: 0 } as never);

    const url = new URL(String(fetchFalso.mock.calls[0][0]));
    expect(url.origin + url.pathname).toBe("http://api.teste/api/v1/series");
    expect(Object.fromEntries(url.searchParams)).toEqual({ indicador: "ocupacao_media", extra: "0" });
  });

  it("codifica valores com espaço e caracteres especiais na query", async () => {
    const fetchFalso = vi.fn().mockResolvedValue(respostaJson([]));
    vi.stubGlobal("fetch", fetchFalso);
    const { apiGet } = await carregarApi("http://api.teste");

    await apiGet("/series", { setor: "agencias viagem & cia" } as never);

    const url = new URL(String(fetchFalso.mock.calls[0][0]));
    expect(url.searchParams.get("setor")).toBe("agencias viagem & cia");
    expect(url.search).not.toContain("& cia");
  });

  it("chama sem query quando não há parâmetros", async () => {
    const fetchFalso = vi.fn().mockResolvedValue(respostaJson([]));
    vi.stubGlobal("fetch", fetchFalso);
    const { apiGet } = await carregarApi("http://api.teste");

    await apiGet("/indicadores");

    expect(String(fetchFalso.mock.calls[0][0])).toBe("http://api.teste/api/v1/indicadores");
  });

  it("pede JSON e repassa os headers e as opções extras (como o signal de cancelamento)", async () => {
    const fetchFalso = vi.fn().mockResolvedValue(respostaJson([]));
    vi.stubGlobal("fetch", fetchFalso);
    const { apiGet } = await carregarApi("http://api.teste");
    const controlador = new AbortController();

    await apiGet("/indicadores", undefined, { signal: controlador.signal, headers: { "X-Teste": "1" } });

    const init = fetchFalso.mock.calls[0][1] as RequestInit;
    expect(init.signal).toBe(controlador.signal);
    expect(init.headers).toEqual({ Accept: "application/json", "X-Teste": "1" });
  });

  it("devolve o corpo JSON de uma resposta 200", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respostaJson([{ indicador_id: "a" }])));
    const { apiGet } = await carregarApi("http://api.teste");

    await expect(apiGet("/indicadores")).resolves.toEqual([{ indicador_id: "a" }]);
  });

  it("lança ApiError com o status e a rota quando a resposta não é 2xx", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respostaJson({ detail: "x" }, 404)));
    const { apiGet, ApiError } = await carregarApi("http://api.teste");

    const erro = await apiGet("/series").catch((e: unknown) => e);

    expect(erro).toBeInstanceOf(ApiError);
    expect(erro).toMatchObject({ status: 404, message: "Falha ao consultar /series (404)" });
  });

  it("propaga o erro de rede do fetch sem transformá-lo em ApiError", async () => {
    const falha = new TypeError("Failed to fetch");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(falha));
    const { apiGet } = await carregarApi("http://api.teste");

    await expect(apiGet("/indicadores")).rejects.toBe(falha);
  });
});
