import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { baixarArquivo, gerarCsv, gerarJson, nomeArquivo, type DadosExportacao } from "@/lib/exportar";

const LICENCA_TEXTO = "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/deed.pt-br)";

function dadosBase(sobrescrever: Partial<DadosExportacao> = {}): DadosExportacao {
  return {
    indicador: { id: "ocupacao_media", nome: "Ocupação média", unidade: "%", periodicidade: "mensal" },
    filtros: { setor: "total", periodo: "Todo o período" },
    fonte: "SMCELT",
    atualizadoEm: "2026-10-01T12:00:00Z",
    pontos: [
      { periodo: "2026-01-01", valor: 61.5 },
      { periodo: "2026-02-01", valor: 70 },
    ],
    ...sobrescrever,
  };
}

describe("nomeArquivo", () => {
  it("junta o id do indicador e o setor, sem extensão", () => {
    expect(nomeArquivo(dadosBase())).toBe("ocupacao_media-total");
    expect(nomeArquivo(dadosBase({ filtros: { setor: "hotelaria", periodo: "x" } }))).toBe("ocupacao_media-hotelaria");
  });
});

describe("gerarCsv", () => {
  it("começa com BOM para o Excel reconhecer UTF-8", () => {
    expect(gerarCsv(dadosBase()).charCodeAt(0)).toBe(0xfeff);
  });

  it("usa ponto e vírgula, quebra de linha CRLF e termina com quebra de linha", () => {
    const csv = gerarCsv(dadosBase());
    expect(csv.endsWith("\r\n")).toBe(true);
    const linhas = csv.slice(1).split("\r\n");
    expect(linhas).toHaveLength(4); // cabeçalho + 2 pontos + vazio depois da última quebra
    expect(linhas[0]).toBe("indicador;periodo;setor;valor;unidade;fonte;atualizado_em;licenca");
  });

  it("escreve cada ponto com vírgula decimal e repete fonte, atualização e licença", () => {
    const linhas = gerarCsv(dadosBase()).slice(1).split("\r\n");
    expect(linhas[1]).toBe(`ocupacao_media;2026-01-01;total;61,5;%;SMCELT;2026-10-01T12:00:00Z;${LICENCA_TEXTO}`);
    expect(linhas[2]).toBe(`ocupacao_media;2026-02-01;total;70;%;SMCELT;2026-10-01T12:00:00Z;${LICENCA_TEXTO}`);
  });

  it("deixa a data de atualização vazia quando a API não informou", () => {
    const linha = gerarCsv(dadosBase({ atualizadoEm: null })).slice(1).split("\r\n")[1];
    expect(linha.split(";")[6]).toBe("");
  });

  it("coloca aspas só nos campos com separador, aspas ou quebra de linha (RFC 4180)", () => {
    const csv = gerarCsv(dadosBase({ fonte: 'Secretaria "Turismo"; SMCELT' }));
    const linha = csv.slice(1).split("\r\n")[1];
    expect(linha).toContain(';"Secretaria ""Turismo""; SMCELT";');
    expect(gerarCsv(dadosBase({ fonte: "Sem problema" }))).not.toContain('"');
  });

  it("sem pontos gera só o cabeçalho", () => {
    expect(gerarCsv(dadosBase({ pontos: [] }))).toBe(
      "﻿indicador;periodo;setor;valor;unidade;fonte;atualizado_em;licenca\r\n",
    );
  });
});

describe("gerarJson", () => {
  it("gera JSON válido com indicador, filtros, fonte, licença e os pontos com o setor", () => {
    const objeto = JSON.parse(gerarJson(dadosBase()));
    expect(objeto).toEqual({
      indicador: { id: "ocupacao_media", nome: "Ocupação média", unidade: "%", periodicidade: "mensal" },
      filtros: { setor: "total", periodo: "Todo o período" },
      fonte: "SMCELT",
      atualizado_em: "2026-10-01T12:00:00Z",
      licenca: { nome: "CC BY 4.0", url: "https://creativecommons.org/licenses/by/4.0/deed.pt-br" },
      dados: [
        { periodo: "2026-01-01", setor: "total", valor: 61.5 },
        { periodo: "2026-02-01", setor: "total", valor: 70 },
      ],
    });
  });

  it("mantém atualizado_em como null quando não há data", () => {
    expect(JSON.parse(gerarJson(dadosBase({ atualizadoEm: null }))).atualizado_em).toBeNull();
  });

  it("indenta com dois espaços para leitura humana", () => {
    expect(gerarJson(dadosBase())).toMatch(/^\{\n {2}"indicador": \{/);
  });
});

describe("baixarArquivo", () => {
  let criarUrl: ReturnType<typeof vi.fn>;
  let revogarUrl: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    vi.useFakeTimers();
    criarUrl = vi.fn(() => "blob:arquivo-falso");
    revogarUrl = vi.fn();
    // O jsdom não implementa essas duas funções estáticas.
    Object.assign(URL, { createObjectURL: criarUrl, revokeObjectURL: revogarUrl });
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    Reflect.deleteProperty(URL, "createObjectURL");
    Reflect.deleteProperty(URL, "revokeObjectURL");
  });

  it("cria um link temporário no documento, clica nele e o remove em seguida", () => {
    let visto: { download: string; href: string; noDocumento: boolean } | null = null;
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      visto = { download: this.download, href: this.href, noDocumento: document.body.contains(this) };
    });

    baixarArquivo("ocupacao_media-total.csv", "conteudo", "text/csv;charset=utf-8");

    expect(visto).toEqual({ download: "ocupacao_media-total.csv", href: "blob:arquivo-falso", noDocumento: true });
    expect(document.querySelector("a[download]")).toBeNull();
  });

  it("gera o Blob com o conteúdo e o tipo informados", () => {
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    baixarArquivo("dados.json", '{"a":1}', "application/json");

    const blob = criarUrl.mock.calls[0][0] as Blob;
    expect(blob).toBeInstanceOf(Blob);
    expect(blob.type).toBe("application/json");
    expect(blob.size).toBe(7);
  });

  it("só libera a URL depois do clique, num tick seguinte", () => {
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    baixarArquivo("dados.csv", "x", "text/csv");
    expect(revogarUrl).not.toHaveBeenCalled();

    vi.runAllTimers();
    expect(revogarUrl).toHaveBeenCalledTimes(1);
    expect(revogarUrl).toHaveBeenCalledWith("blob:arquivo-falso");
  });
});
