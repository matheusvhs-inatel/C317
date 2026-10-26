/** Auditoria local com dados fictícios: nunca usa banco ou credenciais da equipe. */
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdir, writeFile, readFile, access } from "node:fs/promises";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import AxeBuilder from "@axe-core/playwright";
import lighthouse from "lighthouse";

const root = fileURLToPath(new URL("../", import.meta.url));
const output = process.env.QA_OUTPUT ?? fileURLToPath(new URL("../../../docs/milestones/m5-acessibilidade/", import.meta.url));
const chrome = process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
await access(chrome);
await mkdir(output, { recursive: true });
const fonte = "Dados simulados para auditoria local — não são dados oficiais";
const catalogo = [
  { indicador_id: "ocupacao_media", nome: "Taxa de ocupação hoteleira", unidade: "%", periodicidade: "mensal", valor: 79.7 },
  { indicador_id: "leitos", nome: "Leitos disponíveis", unidade: "leitos", periodicidade: "mensal", valor: 905 },
  { indicador_id: "meios_hospedagem", nome: "Meios de hospedagem informantes", unidade: "estabelecimentos", periodicidade: "mensal", valor: 19 },
  { indicador_id: "visitantes", nome: "Fluxo de visitantes", unidade: "visitantes", periodicidade: "mensal", valor: 12241 },
  { indicador_id: "empregos_turismo", nome: "Empregos formais no turismo", unidade: "vínculos", periodicidade: "anual", valor: 1042 },
  { indicador_id: "empresas_turismo", nome: "Empresas do turismo", unidade: "empresas", periodicidade: "anual", valor: 201 },
].map(({ valor: _valor, ...i }) => ({ ...i, descricao: "Série fictícia para auditoria.", fonte, metodologia: "Dados simulados para teste de apresentação." }));
const valores = [79.7, 905, 19, 12241, 1042, 201];
const pontos = catalogo.flatMap((i, indice) => ["total", "hospedagem"].flatMap((setor) =>
  Array.from({ length: 8 }, (_, n) => ({ indicador_id: i.indicador_id, periodo: i.periodicidade === "anual" ? `${2018 + n}-01-01` : `2026-${String(n + 1).padStart(2, "0")}-01`, setor, valor: Number((valores[indice] * (0.7 + n * .3 / 7) * (setor === "total" ? 1 : .8)).toFixed(1)), fonte, atualizado_em: "2026-10-16T12:00:00Z" }))));
const meta = { versao: "auditoria-local", gerado_em: "2026-10-16T12:00:00Z" };
const relatorios = [{ id: 1, numero: 1, ano: 2026, titulo: "Relatório de turismo — dados simulados para auditoria", resumo: "Documento fictício para testar leitura e filtros.", tags: ["turismo"] }];
let modo = "dados";
const api = createServer((req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Content-Type", "application/json");
  if (modo === "erro") { res.writeHead(503); res.end('{}'); return; }
  const url = new URL(req.url, "http://localhost");
  const route = url.pathname.replace("/api/v1", "");
  let dados;
  if (route === "/indicadores") dados = catalogo;
  else if (route === "/meta/atualizacao") dados = meta;
  else if (route === "/dashboard/resumo") dados = catalogo.map((i, n) => ({ indicador_id: i.indicador_id, valor_atual: valores[n], variacao_pct: 5.5, periodo_ref: i.periodicidade === "anual" ? "2025-01-01" : "2026-08-01" }));
  else if (route === "/series") dados = pontos.filter((p) => ["indicador", "setor", "de", "ate"].every((k) => !url.searchParams.get(k) || (k === "indicador" ? p.indicador_id === url.searchParams.get(k) : k === "de" ? p.periodo >= url.searchParams.get(k) : k === "ate" ? p.periodo <= url.searchParams.get(k) : p.setor === url.searchParams.get(k))));
  else if (route === "/relatorios") dados = relatorios;
  else { res.writeHead(404); res.end('{}'); return; }
  res.end(JSON.stringify(modo === "vazio" && Array.isArray(dados) ? [] : dados));
});
await new Promise((resolve, reject) => { api.once("error", reject); api.listen(8031, "127.0.0.1", resolve); });
const server = spawn("npm", ["run", "start", "--", "--hostname", "127.0.0.1", "--port", "3017"], { cwd: root, stdio: ["ignore", "pipe", "pipe"], detached: true });
let log = "";
server.stdout.on("data", (b) => { log += b; });
server.stderr.on("data", (b) => { log += b; });
let browser;
const results = [];
try {
  for (let n = 0; ; n++) {
    try { if ((await fetch("http://127.0.0.1:3017")).ok) break; } catch {}
    if (n === 60) throw new Error(`Servidor não iniciou: ${log}`);
    await new Promise((r) => setTimeout(r, 250));
  }
  browser = await chromium.launch({ executablePath: chrome, headless: true, args: ["--remote-debugging-port=9227"] });
  for (const [nome, viewport] of [["desktop", { width: 1440, height: 1000 }], ["mobile", { width: 390, height: 844 }], ["estreito", { width: 320, height: 720 }], ["tablet", { width: 768, height: 1024 }]]) {
    const context = await browser.newContext({ viewport, reducedMotion: "reduce", serviceWorkers: "block", hasTouch: ["mobile", "estreito"].includes(nome), isMobile: ["mobile", "estreito"].includes(nome) });
    const page = await context.newPage();
    for (const rota of ["/", "/series", "/relatorios", "/metodologia", "/sobre", "/offline"]) {
      await page.goto(`http://127.0.0.1:3017${rota}`);
      await page.waitForTimeout(500);
      const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
      results.push({ viewport: nome, rota, overflow, violations: axe.violations.map(({ id, impact, nodes }) => ({ id, impact, nodes: nodes.map(({ target, failureSummary }) => ({ target, failureSummary })) })) });
      if (["desktop", "mobile", "estreito", "tablet"].includes(nome)) {
        await page.screenshot({ path: `${output}/${nome}-${rota === "/" ? "painel" : rota.slice(1)}.png`, fullPage: true });
      }
      if (nome === "mobile" && rota === "/") {
        const seletor = page.getByRole("combobox").first();
        await seletor.focus();
        const campo = await seletor.boundingBox();
        const barra = await page.getByRole("navigation", { name: "Principal", exact: true }).boundingBox();
        results.push({ check: "foco-fora-da-barra", passou: campo.y >= 0 && campo.y + campo.height <= barra.y });
        const fonteCampo = await seletor.evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
        results.push({ check: "campo-touch-16px", passou: fonteCampo >= 16 });
      }
    }
    if (nome === "desktop") {
      await page.goto("http://127.0.0.1:3017");
      await page.keyboard.press("Tab");
      assert.equal(await page.locator(":focus").textContent().then((s) => s.trim()), "Ir para o conteúdo");
      await page.keyboard.press("Enter");
      // O destino precisa receber foco, não apenas deslocar a rolagem.
      const skipFocus = await page.locator("main").evaluate((e) => e === document.activeElement);
      results.push({ check: "skip-link", passou: skipFocus });
      await page.waitForTimeout(500);
      await page.getByText("Ver dados em tabela").click();
      assert.ok(await page.getByRole("table").isVisible());
      await page.screenshot({ path: `${output}/teclado-tabela.png`, fullPage: true });
      await page.getByRole("button", { name: "Exportar CSV" }).focus();
      const download = page.waitForEvent("download");
      await page.keyboard.press("Enter");
      assert.ok((await download).suggestedFilename().endsWith(".csv"));
      await page.getByRole("link", { name: "Consultar série de Fluxo de visitantes", exact: true }).click();
      await page.waitForURL("**/series?indicador=visitantes");
      await page.waitForFunction(() => document.querySelector("select")?.value === "visitantes");
      const filtros = page.getByRole("combobox");
      await filtros.nth(1).selectOption("2026-03-01");
      await page.waitForURL((u) => u.searchParams.get("de") === "2026-03-01");
      await filtros.nth(2).selectOption("2026-06-01");
      await page.waitForURL((u) => u.searchParams.get("ate") === "2026-06-01");
      await filtros.nth(3).selectOption("hospedagem");
      await page.waitForURL((u) => u.searchParams.get("setor") === "hospedagem");
      await page.waitForFunction(() => document.querySelector(".chart-caption")?.textContent?.includes("4 períodos"));
      await page.getByText("Ver dados em tabela").click();
      assert.equal(await page.locator("table tbody tr").count(), 4);
      const jsonDownload = page.waitForEvent("download");
      await page.getByRole("button", { name: "Exportar JSON" }).click();
      const arquivo = await jsonDownload;
      const exportado = JSON.parse(await readFile(await arquivo.path(), "utf8"));
      assert.equal(exportado.indicador.id, "visitantes");
      assert.equal(exportado.filtros.setor, "hospedagem");
      assert.equal(exportado.dados.length, 4);
      assert.deepEqual(exportado.dados.map((p) => p.periodo), ["2026-03-01", "2026-04-01", "2026-05-01", "2026-06-01"]);
      results.push({ check: "atalho-do-indicador-filtros-url-tabela-exportacao-json", passou: true });
      await page.goto("http://127.0.0.1:3017/series?indicador=empregos_turismo");
      await page.waitForSelector(".recharts-bar");
      results.push({ check: "grafico-anual-barras", passou: true });

    }
    if (nome === "mobile") {
      for (const estado of ["vazio", "erro"]) {
        modo = estado;
        await page.goto("http://127.0.0.1:3017");
        await page.waitForTimeout(500);
        const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
        results.push({ check: `estado-${estado}`, violations: axe.violations.map(({ id }) => id) });
        await page.screenshot({ path: `${output}/mobile-${estado}.png`, fullPage: true });
      }
      modo = "dados";
      await page.goto("http://127.0.0.1:3017");
      await page.waitForTimeout(500);
      const fonteAntes = await page.locator(".page-heading p").evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
      await page.addStyleTag({ content: "html { font-size: 200%; }" });
      const fonteDepois = await page.locator(".page-heading p").evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
      results.push({ check: "texto-200-porcento", fonteAntes, fonteDepois, passou: fonteDepois / fonteAntes >= 1.9, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
      await page.screenshot({ path: `${output}/mobile-texto-200.png`, fullPage: true });
    }
    await context.close();
  }
  const pwaContext = await browser.newContext();
  const pwaPage = await pwaContext.newPage();
  await pwaPage.goto("http://127.0.0.1:3017");
  await pwaPage.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  await pwaPage.reload();
  const manifest = await pwaPage.evaluate(async () => (await fetch(document.querySelector('link[rel="manifest"]').href)).json());
  assert.ok(manifest.icons.some((i) => i.sizes === "192x192") && manifest.icons.some((i) => i.sizes === "512x512"));
  await pwaContext.setOffline(true);
  await pwaPage.goto("http://127.0.0.1:3017/relatorios");
  assert.match(await pwaPage.locator("main").textContent(), /conexão|offline/i);
  results.push({ check: "pwa-manifesto-e-fallback-offline", passou: true });
  await pwaPage.screenshot({ path: `${output}/pwa-offline.png`, fullPage: true });
  await pwaContext.close();
  const report = await lighthouse("http://127.0.0.1:3017", { port: 9227, output: "html", onlyCategories: ["accessibility", "best-practices", "seo"], logLevel: "error" });
  await writeFile(`${output}/lighthouse.html`, report.report);
  const reportPage = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  await reportPage.goto(new URL(`file://${output}/lighthouse.html`).href);
  await reportPage.screenshot({ path: `${output}/lighthouse-resumo.png` });
  await reportPage.close();
  const screenshot = report.lhr.audits["full-page-screenshot"]?.details?.screenshot?.data;
  if (screenshot) await writeFile(`${output}/lighthouse-pagina.png`, Buffer.from(screenshot.split(",")[1], "base64"));
  const summary = { ambiente: "Chrome headless, build de produção, API local fictícia; sem dispositivo físico", data: new Date().toISOString(), resultados: results, lighthouse: Object.fromEntries(Object.entries(report.lhr.categories).map(([k, v]) => [k, v.score])), lighthouseFalhas: Object.entries(report.lhr.audits).filter(([, a]) => a.score !== null && a.score < 1).map(([id, a]) => ({ id, title: a.title, score: a.score })) };
  await writeFile(`${output}/resultado.json`, JSON.stringify(summary, null, 2) + "\n");
  console.log(JSON.stringify(summary, null, 2));
  if (results.some((r) => r.overflow || r.passou === false || r.violations?.length) || report.lhr.categories.accessibility.score < 1 || report.lhr.audits["label-content-name-mismatch"]?.score === 0) process.exitCode = 1;
} finally {
  await browser?.close();
  try { process.kill(-server.pid, "SIGTERM"); } catch {}
  await new Promise((resolve) => api.close(resolve));
}
