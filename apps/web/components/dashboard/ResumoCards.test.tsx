import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ResumoCards } from "@/components/dashboard/ResumoCards";
import type { Indicador, ResumoCard } from "@/lib/types";

function indicador(parcial: Partial<Indicador> = {}) {
  return {
    indicador_id: "ocupacao_media",
    nome: "Ocupação média",
    unidade: "%",
    descricao: null,
    fonte: "SMCELT",
    metodologia: null,
    periodicidade: "mensal",
    ...parcial,
  } as Indicador;
}

function card(parcial: Partial<ResumoCard> = {}) {
  return {
    indicador_id: "ocupacao_media",
    valor_atual: 78.5,
    variacao_pct: 3.2,
    periodo_ref: "2026-08-01",
    ...parcial,
  } as ResumoCard;
}

function catalogo(...indicadores: Indicador[]) {
  return new Map(indicadores.map((i) => [i.indicador_id, i]));
}

function renderizar(cards: ResumoCard[], mapa = catalogo(indicador())) {
  render(<ResumoCards cards={cards} catalogo={mapa} />);
  return screen.getAllByRole("listitem");
}

describe("ResumoCards", () => {
  it("renderiza a lista acessível com um item por indicador", () => {
    const itens = renderizar(
      [card(), card({ indicador_id: "permanencia", valor_atual: 2.4 })],
      catalogo(indicador(), indicador({ indicador_id: "permanencia", nome: "Permanência", unidade: "dias" })),
    );
    expect(screen.getByRole("list", { name: "Resumo dos indicadores" })).toBeInTheDocument();
    expect(itens).toHaveLength(2);
  });

  it("mostra nome, período e valor com % colado ao número", () => {
    const [item] = renderizar([card()]);
    expect(within(item).getByRole("heading", { level: 3, name: "Ocupação média" })).toBeInTheDocument();
    expect(within(item).getByText("ago/2026")).toBeInTheDocument();
    expect(item.querySelector(".indicator-value")?.textContent).toBe("78,5%");
  });

  it("mostra a unidade separada do número quando não é %", () => {
    const [item] = renderizar(
      [card({ indicador_id: "gasto", valor_atual: 1234.5 })],
      catalogo(indicador({ indicador_id: "gasto", nome: "Gasto médio", unidade: "R$" })),
    );
    expect(item.querySelector(".indicator-value")?.firstChild?.textContent).toBe("1.234,5");
    expect(within(item).getByText("R$").tagName).toBe("SPAN");
  });

  it("formata o período conforme a periodicidade do indicador", () => {
    const [item] = renderizar(
      [card({ periodo_ref: "2025-01-01" })],
      catalogo(indicador({ periodicidade: "anual" })),
    );
    expect(within(item).getByText("2025")).toBeInTheDocument();
  });

  it("variação positiva mostra sinal de mais, texto de comparação e seta para cima", () => {
    const [item] = renderizar([card({ variacao_pct: 3.2 })]);
    expect(item.querySelector(".indicator-change")?.textContent).toBe("+3,2%ante período anterior");
    expect(item.querySelector("svg.lucide-arrow-up-right")).not.toBeNull();
  });

  it("variação negativa mostra sinal de menos e seta para baixo", () => {
    const [item] = renderizar([card({ variacao_pct: -1.5 })]);
    expect(item.querySelector(".indicator-change")?.textContent).toBe("-1,5%ante período anterior");
    expect(item.querySelector("svg.lucide-arrow-down-right")).not.toBeNull();
  });

  it("variação zero não tem sinal e usa o ícone neutro", () => {
    const [item] = renderizar([card({ variacao_pct: 0 })]);
    expect(item.querySelector(".indicator-change")?.textContent).toBe("0,0%ante período anterior");
    expect(item.querySelector("svg.lucide-minus")).not.toBeNull();
  });

  it("sem variação mostra 'Sem comparação' e omite o texto de período anterior", () => {
    const [item] = renderizar([card({ variacao_pct: null })]);
    expect(within(item).getByText("Sem comparação")).toBeInTheDocument();
    expect(within(item).queryByText("ante período anterior")).toBeNull();
  });

  it("sem valor mostra travessão", () => {
    const [item] = renderizar([card({ valor_atual: null })]);
    expect(item.querySelector(".indicator-value")?.textContent).toBe("—%");
  });

  it("indicador fora do catálogo usa o id como nome e a data completa como período", () => {
    const [item] = renderizar([card({ indicador_id: "novo_indicador", periodo_ref: "2026-08-05" })], catalogo());
    expect(within(item).getByRole("heading", { level: 3, name: "novo_indicador" })).toBeInTheDocument();
    expect(within(item).getByText("05/08/2026")).toBeInTheDocument();
  });

  it("o link leva à série do indicador, com o id codificado na URL", () => {
    const [item] = renderizar(
      [card({ indicador_id: "a b&c" })],
      catalogo(indicador({ indicador_id: "a b&c", nome: "Indicador especial" })),
    );
    const link = within(item).getByRole("link", { name: "Consultar série de Indicador especial" });
    expect(link).toHaveAttribute("href", "/series?indicador=a%20b%26c");
  });

  it("sem cards renderiza a lista vazia", () => {
    render(<ResumoCards cards={[]} catalogo={catalogo()} />);
    expect(screen.getByRole("list", { name: "Resumo dos indicadores" })).toBeEmptyDOMElement();
  });
});
