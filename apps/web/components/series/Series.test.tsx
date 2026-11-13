import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { Series } from "@/components/series/Series";

const mocks = vi.hoisted(() => ({
  busca: { atual: new URLSearchParams() },
  replace: vi.fn(),
  useApi: vi.fn(),
  exportar: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useSearchParams: () => mocks.busca.atual,
  useRouter: () => ({ replace: mocks.replace }),
  usePathname: () => "/series",
}));

vi.mock("@/lib/useApi", () => ({
  useApi: mocks.useApi,
  ehNaoEncontrado: (erro: { status?: number }) => erro.status === 404,
}));

// Gráfico e exportação têm testes próprios; aqui só interessa o que a consulta passa para eles.
vi.mock("@/components/GraficoSerie", () => ({
  GraficoSerie: () => <div data-testid="grafico" />,
  FonteAtualizacao: ({ fonte }: { fonte: string }) => <p data-testid="fonte">{fonte}</p>,
  pontosDoGrafico: (pontos: { periodo: string; setor: string; valor: number }[], setor: string) =>
    pontos.filter((p) => p.setor === setor).map((p) => ({ periodo: p.periodo, valor: p.valor })),
  ultimaAtualizacao: () => "2026-10-01",
}));

vi.mock("@/components/ExportarDados", () => ({
  ExportarDados: (props: unknown) => {
    mocks.exportar(props);
    return <div data-testid="exportar" />;
  },
}));

const CATALOGO = [
  { indicador_id: "ocupacao_media", nome: "Ocupação média", unidade: "%", descricao: null, fonte: "Fonte do catálogo", metodologia: null, periodicidade: "mensal" },
  { indicador_id: "adr", nome: "Diária média", unidade: "R$", descricao: null, fonte: "Fonte do catálogo", metodologia: null, periodicidade: "mensal" },
];

function ponto(periodo: string, setor: string, valor: number) {
  return { indicador_id: "ocupacao_media", periodo, setor, valor, fonte: "Fonte A", atualizado_em: "2026-10-01T00:00:00Z" };
}

const DOMINIO = [
  ponto("2026-01-01", "total", 60),
  ponto("2026-02-01", "total", 65),
  ponto("2026-03-01", "total", 70),
  ponto("2026-01-01", "hotelaria", 50),
  ponto("2026-02-01", "hotelaria", 55),
];

type Estado = { estado: unknown; recarregar: () => void };
const ok = (dados: unknown): Estado => ({ estado: { status: "ok", dados }, recarregar: vi.fn() });
const carregando = (): Estado => ({ estado: { status: "carregando" }, recarregar: vi.fn() });
const erro = (e: object = new Error("falhou")): Estado => ({ estado: { status: "erro", erro: e }, recarregar: vi.fn() });

/** Simula as quatro consultas: catálogo, metadados, domínio da série (só indicador) e série filtrada. */
function api(parcial: { catalogo?: Estado; meta?: Estado; dominio?: Estado; consulta?: Estado } = {}) {
  const config = {
    catalogo: ok(CATALOGO),
    meta: ok({ versao: "2026.10.1", gerado_em: "2026-10-01T12:00:00Z" }),
    dominio: ok(DOMINIO),
    consulta: ok(DOMINIO.filter((p) => p.setor === "total")),
    ...parcial,
  };
  mocks.useApi.mockImplementation((rota: string | null, params?: Record<string, unknown>) => {
    if (rota === "/indicadores") return config.catalogo;
    if (rota === "/meta/atualizacao") return config.meta;
    if (rota === "/series") return params && "setor" in params ? config.consulta : config.dominio;
    return carregando(); // rota nula: a consulta filtrada ainda não pode ser feita
  });
  return config;
}

function abrir(query = "") {
  mocks.busca.atual = new URLSearchParams(query);
  return { usuario: userEvent.setup(), ...render(<Series />) };
}

const filtro = (nome: string) => screen.getByLabelText(nome) as HTMLSelectElement;
const opcoes = (select: HTMLSelectElement) => within(select).getAllByRole("option").map((o) => o.textContent);

beforeEach(() => {
  mocks.busca.atual = new URLSearchParams();
  api();
});

describe("Series — filtros", () => {
  it("monta os quatro filtros com as opções do catálogo e da série, com o setor total primeiro", () => {
    abrir();
    expect(screen.getByRole("form", { name: "Filtros da série" })).toBeInTheDocument();
    expect(opcoes(filtro("Indicador"))).toEqual(["Ocupação média", "Diária média"]);
    expect(opcoes(filtro("De"))).toEqual(["Início da série", "jan/2026", "fev/2026", "mar/2026"]);
    expect(opcoes(filtro("Até"))).toEqual(["Último período", "jan/2026", "fev/2026", "mar/2026"]);
    expect(opcoes(filtro("Setor"))).toEqual(["Total", "Hotelaria"]);
    expect(filtro("Setor").value).toBe("total");
  });

  it("usa o indicador da URL e, sem ele, o primeiro do catálogo", () => {
    abrir("indicador=adr");
    expect(filtro("Indicador").value).toBe("adr");
  });

  it("escolher um setor que não é o padrão grava o setor na URL", async () => {
    const { usuario } = abrir();
    await usuario.selectOptions(filtro("Setor"), "hotelaria");
    expect(mocks.replace).toHaveBeenCalledWith("/series?setor=hotelaria", { scroll: false });
  });

  it("voltar ao setor padrão remove o parâmetro da URL", async () => {
    const { usuario } = abrir("setor=hotelaria");
    expect(filtro("Setor").value).toBe("hotelaria");
    await usuario.selectOptions(filtro("Setor"), "total");
    expect(mocks.replace).toHaveBeenCalledWith("/series", { scroll: false });
  });

  it("escolher o período inicial grava 'de' e preserva os outros parâmetros", async () => {
    const { usuario } = abrir("indicador=ocupacao_media&setor=hotelaria");
    await usuario.selectOptions(filtro("De"), "2026-02-01");
    expect(mocks.replace).toHaveBeenCalledWith("/series?indicador=ocupacao_media&setor=hotelaria&de=2026-02-01", { scroll: false });
  });

  it("o filtro 'Até' só oferece períodos a partir do 'De' (e vice-versa)", () => {
    abrir("de=2026-02-01");
    expect(opcoes(filtro("Até"))).toEqual(["Último período", "fev/2026", "mar/2026"]);
    expect(opcoes(filtro("De"))).toEqual(["Início da série", "jan/2026", "fev/2026", "mar/2026"]);
  });

  it("escolher 'Até' limita os períodos do 'De'", () => {
    abrir("ate=2026-02-01");
    expect(opcoes(filtro("De"))).toEqual(["Início da série", "jan/2026", "fev/2026"]);
  });

  it("trocar o indicador zera período e setor, mantendo só o indicador novo", async () => {
    const { usuario } = abrir("indicador=ocupacao_media&de=2026-01-01&ate=2026-03-01&setor=hotelaria");
    await usuario.selectOptions(filtro("Indicador"), "adr");
    expect(mocks.replace).toHaveBeenCalledWith("/series?indicador=adr", { scroll: false });
  });

  it("valores da URL que não existem na série são ignorados e o botão de redefinir fica desabilitado", () => {
    abrir("de=1999-01-01&ate=2099-12-01&setor=inexistente");
    expect(filtro("De").value).toBe("");
    expect(filtro("Até").value).toBe("");
    expect(filtro("Setor").value).toBe("total");
    expect(screen.getByRole("button", { name: "Redefinir filtros" })).toBeDisabled();
  });

  it("intervalo invertido (de depois de ate) é descartado por inteiro", () => {
    abrir("de=2026-03-01&ate=2026-01-01");
    expect(filtro("De").value).toBe("");
    expect(filtro("Até").value).toBe("");
  });

  it("com filtros ativos o botão 'Redefinir filtros' remove período e setor e preserva o indicador", async () => {
    const { usuario } = abrir("indicador=adr&de=2026-01-01&setor=hotelaria");
    const botao = screen.getByRole("button", { name: "Redefinir filtros" });
    expect(botao).toBeEnabled();
    await usuario.click(botao);
    expect(mocks.replace).toHaveBeenCalledWith("/series?indicador=adr", { scroll: false });
  });

  it("com um único setor o filtro de setor fica desabilitado", () => {
    api({ dominio: ok(DOMINIO.filter((p) => p.setor === "total")) });
    abrir();
    expect(filtro("Setor")).toBeDisabled();
  });
});

describe("Series — dados e exportação", () => {
  it("sem filtro, entrega à exportação o recorte 'Todo o período', a fonte dos pontos e a data de atualização", () => {
    abrir();
    expect(screen.getByTestId("grafico")).toBeInTheDocument();
    expect(screen.getByTestId("exportar")).toBeInTheDocument();
    expect(mocks.exportar).toHaveBeenLastCalledWith({
      dados: {
        indicador: { id: "ocupacao_media", nome: "Ocupação média", unidade: "%", periodicidade: "mensal" },
        filtros: { setor: "total", periodo: "Todo o período" },
        fonte: "Fonte A",
        atualizadoEm: "2026-10-01",
        pontos: [
          { periodo: "2026-01-01", valor: 60 },
          { periodo: "2026-02-01", valor: 65 },
          { periodo: "2026-03-01", valor: 70 },
        ],
      },
    });
  });

  it("descreve o intervalo escolhido no recorte exportado", () => {
    abrir("de=2026-01-01&ate=2026-02-01");
    const { dados } = mocks.exportar.mock.lastCall![0] as { dados: { filtros: { periodo: string } } };
    expect(dados.filtros.periodo).toBe("jan/2026 a fev/2026");
  });

  it("com só o início ou só o fim, usa 'início da série' e 'último período'", () => {
    abrir("de=2026-02-01");
    expect((mocks.exportar.mock.lastCall![0] as { dados: { filtros: { periodo: string } } }).dados.filtros.periodo).toBe(
      "fev/2026 a último período",
    );
  });

  it("série sem dados para o filtro não mostra gráfico nem exportação e oferece limpar os filtros", async () => {
    api({ consulta: ok([]) });
    const { usuario } = abrir("setor=hotelaria");
    expect(screen.queryByTestId("grafico")).toBeNull();
    expect(screen.queryByTestId("exportar")).toBeNull();
    await usuario.click(screen.getByRole("button", { name: "Limpar filtros" }));
    expect(mocks.replace).toHaveBeenCalledWith("/series", { scroll: false });
  });

  it("enquanto a série carrega não mostra gráfico nem exportação", () => {
    api({ consulta: carregando() });
    abrir();
    expect(screen.queryByTestId("grafico")).toBeNull();
    expect(screen.queryByTestId("exportar")).toBeNull();
  });

  it("sem pontos publicados para o indicador, os filtros de período ficam desabilitados", () => {
    api({ dominio: ok([]), consulta: carregando() });
    abrir();
    expect(filtro("De")).toBeDisabled();
    expect(filtro("Até")).toBeDisabled();
  });

  it("usa a fonte do catálogo quando a série não traz pontos com fonte", () => {
    api({ consulta: ok([]) });
    abrir();
    expect(screen.getByTestId("fonte")).toHaveTextContent("Fonte do catálogo");
  });
});

describe("Series — erros e estados", () => {
  it("falha no catálogo mostra o erro e o botão de tentar de novo recarrega o catálogo", async () => {
    const config = api({ catalogo: erro() });
    const { usuario } = abrir();
    expect(screen.getByText(/Não foi possível carregar os indicadores/)).toBeInTheDocument();
    expect(screen.queryByRole("form")).toBeNull();
    await usuario.click(screen.getByRole("button"));
    expect(config.catalogo.recarregar).toHaveBeenCalledTimes(1);
  });

  it("enquanto o catálogo carrega não mostra os filtros", () => {
    api({ catalogo: carregando() });
    abrir();
    expect(screen.queryByRole("form")).toBeNull();
  });

  it("catálogo vazio não mostra os filtros", () => {
    api({ catalogo: ok([]) });
    abrir();
    expect(screen.queryByRole("form")).toBeNull();
  });

  it("falha ao carregar a série do indicador mostra o erro e recarrega só o domínio", async () => {
    const config = api({ dominio: erro() });
    const { usuario } = abrir();
    expect(screen.getByText("Não foi possível carregar a série deste indicador.")).toBeInTheDocument();
    await usuario.click(screen.getByRole("button", { name: /tentar/i }));
    expect(config.dominio.recarregar).toHaveBeenCalledTimes(1);
  });

  it("metadados indisponíveis (erro que não é 404) mostram um aviso discreto", () => {
    api({ meta: erro(Object.assign(new Error("fora do ar"), { status: 500 })) });
    abrir();
    expect(screen.getByText("A data da última atualização não pôde ser consultada agora.")).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "Filtros da série" })).toBeInTheDocument();
  });

  it("404 nos metadados significa 'nada publicado ainda' e não gera aviso", () => {
    api({ meta: erro(Object.assign(new Error("não existe"), { status: 404 })) });
    abrir();
    expect(screen.queryByText(/não pôde ser consultada/)).toBeNull();
  });
});
