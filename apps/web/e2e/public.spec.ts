import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import type { Page } from "@playwright/test";
import { test, expect } from "./fixtures";

async function filter_lodging(page: Page, end: "2026-02-01" | "2026-03-01" = "2026-02-01") {
  await page.getByRole("combobox", { name: "De", exact: true }).selectOption("2026-02-01");
  await expect(page).toHaveURL(/de=2026-02-01/);
  await page.getByRole("combobox", { name: "Até", exact: true }).selectOption(end);
  await expect(page).toHaveURL(new RegExp(`ate=${end}`));
  await page.getByRole("combobox", { name: "Setor", exact: true }).selectOption("hospedagem");
  await expect(page).toHaveURL(/setor=hospedagem/);
  await expect(page.getByRole("img", { name: /Leitos disponíveis — evolução/ })).toHaveAccessibleName(
    end === "2026-02-01" ? /1 pontos, de fev\/2026 a fev\/2026/ : /2 pontos, de fev\/2026 a mar\/2026/,
  );
}

test("UC02 — filtros atualizam a consulta, o gráfico e a tabela; o link preserva o recorte", async ({ page }, test_info) => {
  await page.goto("/series");
  const chart = page.getByRole("img", { name: /Leitos disponíveis — evolução/ });
  await expect(chart).toHaveAccessibleName(/3 pontos, de jan\/2026 a mar\/2026/);
  await expect(chart.locator("svg.recharts-surface")).toBeVisible();
  const original_path = await chart.locator("path.recharts-area-curve").getAttribute("d");

  const filtered_response = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.pathname === "/api/v1/series" && url.searchParams.get("de") === "2026-02-01"
      && url.searchParams.get("ate") === "2026-03-01" && url.searchParams.get("setor") === "hospedagem";
  });
  const [response] = await Promise.all([filtered_response, filter_lodging(page, "2026-03-01")]);
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual([{
    indicador_id: "leitos", periodo: "2026-02-01", setor: "hospedagem", valor: 25.5,
    fonte: "Dados fictícios do E2E", atualizado_em: "2026-10-30T12:00:00Z",
  }, {
    indicador_id: "leitos", periodo: "2026-03-01", setor: "hospedagem", valor: 75.75,
    fonte: "Dados fictícios do E2E", atualizado_em: "2026-10-30T12:00:00Z",
  }]);
  await expect(chart.locator("path.recharts-area-curve")).not.toHaveAttribute("d", original_path!);
  await page.getByText("Ver dados em tabela", { exact: true }).click();
  const table = page.getByRole("table", { name: /Leitos disponíveis — evolução/ });
  await expect(table.locator("tbody tr")).toHaveCount(2);
  await expect(table.getByRole("cell")).toHaveText(["fev/2026", "25,5", "mar/2026", "75,8"]);
  const source = page.locator("p.source-note");
  await expect(source).toBeVisible();
  await expect(source).toContainText("Fonte: Dados fictícios do E2E");
  await expect(source).toContainText("Última atualização: 30/10/2026");
  await test_info.attach("Série filtrada", { body: await page.screenshot({ fullPage: true }), contentType: "image/png" });

  await page.reload();
  await expect(page.getByRole("combobox", { name: "Setor", exact: true })).toHaveValue("hospedagem");
  await expect(chart).toHaveAccessibleName(/2 pontos/);
  await page.getByRole("button", { name: "Redefinir filtros", exact: true }).click();
  await expect(chart).toHaveAccessibleName(/3 pontos/);
  await expect(page).toHaveURL(/\/series$/);
});

test("UC02 — recorte sem dados mostra a explicação e permite limpar os filtros", async ({ page }) => {
  await page.goto("/series");
  await expect(page.getByRole("img", { name: /Leitos disponíveis — evolução/ })).toBeVisible();
  await page.getByRole("combobox", { name: "De", exact: true }).selectOption("2026-01-01");
  await expect(page).toHaveURL(/de=2026-01-01/);
  await page.getByRole("combobox", { name: "Até", exact: true }).selectOption("2026-01-01");
  await expect(page).toHaveURL(/ate=2026-01-01/);
  await page.getByRole("combobox", { name: "Setor", exact: true }).selectOption("hospedagem");
  await expect(page.getByText(/Ainda não há publicação para o filtro escolhido/)).toBeVisible();
  await expect(page.getByRole("img", { name: /Leitos disponíveis — evolução/ })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Exportar CSV", exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Limpar filtros", exact: true }).click();
  await expect(page.getByRole("img", { name: /Leitos disponíveis — evolução/ })).toHaveAccessibleName(/3 pontos/);
});

test("UC02 — indicador sem publicação tem mensagem própria", async ({ page }) => {
  await page.goto("/series");
  await page.getByRole("combobox", { name: "Indicador", exact: true }).selectOption("visitantes");
  await expect(page.getByText("Ainda não há publicação para este indicador. Volte em breve.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Exportar CSV", exact: true })).toHaveCount(0);
});

test("UC03 — CSV baixado contém somente os pontos filtrados e mantém fonte e licença", async ({ page }, test_info) => {
  await page.goto("/series");
  await filter_lodging(page);
  const downloading = page.waitForEvent("download");
  await page.getByRole("button", { name: "Exportar CSV", exact: true }).click();
  const download = await downloading;
  expect(await download.failure()).toBeNull();
  expect(download.suggestedFilename()).toBe("leitos-hospedagem.csv");
  const file = test_info.outputPath("leitos-hospedagem.csv");
  await download.saveAs(file);
  const bytes = await readFile(file);
  expect(bytes.subarray(0, 3).toString("hex")).toBe("efbbbf");
  expect(bytes.toString("utf8").slice(1).trimEnd().split("\r\n")).toEqual([
    "indicador;periodo;setor;valor;unidade;fonte;atualizado_em;licenca",
    "leitos;2026-02-01;hospedagem;25,5;leitos;Dados fictícios do E2E;2026-10-30T12:00:00Z;"
      + "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/deed.pt-br)",
  ]);
  await test_info.attach("CSV recebido", { path: file, contentType: "text/csv" });
});

test("UC05 — filtros selecionam o relatório e o link entrega o PDF através da API", async ({ page, sandbox }, test_info) => {
  await page.goto("/relatorios");
  await expect(page.getByRole("heading", { name: "Relatório anterior do E2E", exact: true })).toBeVisible();
  await page.getByRole("combobox", { name: "Ano", exact: true }).selectOption("2026");
  await page.getByRole("combobox", { name: "Tema", exact: true }).selectOption("eventos");
  await expect(page.getByRole("heading", { name: "Relatório anterior do E2E", exact: true })).toHaveCount(0);
  const link = page.getByRole("link", { name: /Baixar PDF\s*:\s*Relatório E2E de turismo/ });
  await expect(link).toHaveAttribute("href", "http://127.0.0.1:8125/api/v1/relatorios/1/download");
  const redirecting = page.context().waitForEvent("response", (response) => (
    response.url() === "http://127.0.0.1:8125/api/v1/relatorios/1/download"
  ));
  // O link abre outra aba: o download pode pertencer à página original ou ao popup.
  const downloading = page.context().waitForEvent("download");
  await link.click();
  expect((await redirecting).status()).toBe(307);
  const download = await downloading;
  expect(await download.failure()).toBeNull();
  expect(download.suggestedFilename()).toBe("relatorio.pdf");
  const file = test_info.outputPath("relatorio.pdf");
  await download.saveAs(file);
  const bytes = await readFile(file);
  expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
  expect(createHash("sha256").update(bytes).digest("hex")).toBe(sandbox.pdf_sha256);
  await test_info.attach("PDF recebido", { path: file, contentType: "application/pdf" });
});
