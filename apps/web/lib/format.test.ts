import { describe, expect, it } from "vitest";
import {
  formatarDataPublicacao,
  formatarNumero,
  formatarNumeroCompacto,
  formatarPeriodo,
  formatarVariacao,
  rotuloSetor,
  valorEUnidade,
} from "@/lib/format";

/** O Intl usa espaço não separável em alguns locais; normaliza para comparar texto legível. */
const texto = (valor: string) => valor.replace(/[  ]/g, " ");

describe("formatarNumero", () => {
  it("usa vírgula decimal, ponto de milhar e no máximo uma casa decimal", () => {
    expect(formatarNumero(1234.56)).toBe("1.234,6");
    expect(formatarNumero(78.54)).toBe("78,5");
    expect(formatarNumero(1000000)).toBe("1.000.000");
  });

  it("mostra zero como número, não como ausente", () => {
    expect(formatarNumero(0)).toBe("0");
  });

  it("mostra travessão quando não há valor", () => {
    expect(formatarNumero(null)).toBe("—");
    expect(formatarNumero(undefined)).toBe("—");
  });
});

describe("formatarNumeroCompacto", () => {
  it("abrevia milhares e milhões em português", () => {
    expect(texto(formatarNumeroCompacto(1500))).toBe("1,5 mil");
    expect(texto(formatarNumeroCompacto(2500000))).toBe("2,5 mi");
  });

  it("mantém números pequenos como estão", () => {
    expect(formatarNumeroCompacto(999)).toBe("999");
  });
});

describe("valorEUnidade", () => {
  it("cola o % no número e deixa a unidade vazia", () => {
    expect(valorEUnidade(78.5, "%")).toEqual({ texto: "78,5", sufixo: "%", unidade: "" });
  });

  it("mantém as demais unidades separadas do número", () => {
    expect(valorEUnidade(1234.5, "R$")).toEqual({ texto: "1.234,5", sufixo: "", unidade: "R$" });
    expect(valorEUnidade(3, "pessoas")).toEqual({ texto: "3", sufixo: "", unidade: "pessoas" });
  });

  it("usa travessão quando o valor está ausente", () => {
    expect(valorEUnidade(null, "%")).toEqual({ texto: "—", sufixo: "%", unidade: "" });
  });
});

describe("formatarVariacao", () => {
  it("trata o valor como percentual (13.7 vira +13,7%)", () => {
    expect(formatarVariacao(13.7)).toBe("+13,7%");
  });

  it("mostra sinal negativo e sempre uma casa decimal", () => {
    expect(formatarVariacao(-2.5)).toBe("-2,5%");
    expect(formatarVariacao(3)).toBe("+3,0%");
  });

  it("não coloca sinal em variação zero", () => {
    expect(formatarVariacao(0)).toBe("0,0%");
  });

  it("devolve null quando não há comparação", () => {
    expect(formatarVariacao(null)).toBeNull();
    expect(formatarVariacao(undefined)).toBeNull();
  });
});

describe("formatarPeriodo", () => {
  it("mensal mostra mês abreviado e ano", () => {
    expect(formatarPeriodo("2026-08-01", "mensal")).toBe("ago/2026");
    expect(formatarPeriodo("2026-01-01", "mensal")).toBe("jan/2026");
    expect(formatarPeriodo("2026-12-01", "mensal")).toBe("dez/2026");
  });

  it("anual mostra só o ano", () => {
    expect(formatarPeriodo("2025-01-01", "anual")).toBe("2025");
  });

  it("sem periodicidade conhecida mostra a data completa dd/mm/aaaa", () => {
    expect(formatarPeriodo("2026-08-05")).toBe("05/08/2026");
    expect(formatarPeriodo("2026-08-05", "semanal")).toBe("05/08/2026");
  });

  it("ignora a parte de hora e não desloca o dia por causa do fuso", () => {
    expect(formatarPeriodo("2026-01-01T00:00:00Z", "mensal")).toBe("jan/2026");
    expect(formatarPeriodo("2026-03-01T00:00:00+00:00")).toBe("01/03/2026");
  });

  it("usa travessão quando não há data", () => {
    expect(formatarPeriodo(null, "mensal")).toBe("—");
    expect(formatarPeriodo(undefined)).toBe("—");
    expect(formatarPeriodo("")).toBe("—");
  });
});

describe("formatarDataPublicacao", () => {
  it("mostra a data na hora de Brasília", () => {
    expect(formatarDataPublicacao("2026-10-01T15:00:00Z")).toBe("01/10/2026");
  });

  it("recua o dia quando em UTC já é o dia seguinte mas em Brasília ainda não", () => {
    // 02:30 UTC de 01/10 ainda é 23:30 de 30/09 em Brasília (UTC-3).
    expect(formatarDataPublicacao("2026-10-01T02:30:00Z")).toBe("30/09/2026");
  });

  it("devolve 'indisponível' para ausente ou inválido", () => {
    expect(formatarDataPublicacao(null)).toBe("indisponível");
    expect(formatarDataPublicacao(undefined)).toBe("indisponível");
    expect(formatarDataPublicacao("")).toBe("indisponível");
    expect(formatarDataPublicacao("isto não é data")).toBe("indisponível");
  });
});

describe("rotuloSetor", () => {
  it("troca sublinhado por espaço e põe a primeira letra em maiúscula", () => {
    expect(rotuloSetor("agencias_viagem")).toBe("Agencias viagem");
    expect(rotuloSetor("total")).toBe("Total");
    expect(rotuloSetor("meios_de_hospedagem")).toBe("Meios de hospedagem");
  });
});
