/** Auditoria local com dados fictícios: nunca usa banco ou credenciais da equipe. */
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdir, writeFile, access } from "node:fs/promises";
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
  { indicador_id: "visitantes", nome: "Visitantes", unidade: "visitantes", periodicidade: "mensal", descricao: "Fluxo de visitantes por mês.", fonte, metodologia: "Contagem mensal simulada." },
  { indicador_id: "empregos", nome: "Empregos no turismo", unidade: "empregos", periodicidade: "anual", descricao: "Vínculos por setor.", fonte, metodologia: "Série anual simulada." },
];
const pontos = catalogo.flatMap((i) => ["total", "hospedagem"].flatMap((setor) =>
  Array.from({ length: 8 }, (_, n) => ({ indicador_id: i.indicador_id, periodo: `2026-${String(n + 1).padStart(2, "0")}-01`, setor, valor: (n + 1) * 150, fonte, atualizado_em: "2026-10-16T12:00:00Z" }))));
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
  else if (route === "/dashboard/resumo") dados = catalogo.map((i) => ({ indicador_id: i.indicador_id, valor_atual: 1200, variacao_pct: 5.5, periodo_ref: "2026-08-01" }));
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
      if (["desktop", "mobile"].includes(nome) && ["/", "/relatorios"].includes(rota)) {
        await page.screenshot({ path: `${output}/${nome}-${rota === "/" ? "painel" : "relatorios"}.png`, fullPage: true });
      }
      if (nome === "mobile" && rota === "/") {
        const seletor = page.getByLabel("Indicador", { exact: true });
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
      await page.addStyleTag({ content: "html { font-size: 200%; }" });
      results.push({ check: "texto-200-porcento", overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
      await page.screenshot({ path: `${output}/mobile-texto-200.png`, fullPage: true });
    }
    await context.close();
  }
  // O axe não calcula contraste de fundos em gradiente: conferir todos os stops/intermediários.
  function luminancia(rgb) {
    return rgb.map((v) => v / 255).map((v) => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((s, v, n) => s + v * [.2126, .7152, .0722][n], 0);
  }
  const cores = [[10, 74, 173], [108, 92, 224], [199, 80, 214]];
  const contraste = Array.from({ length: 101 }, (_, n) => {
    const t = n / 100, i = t <= .55 ? 0 : 1, f = i === 0 ? t / .55 : (t - .55) / .45;
    const rgb = cores[i].map((v, c) => (v + (cores[i + 1][c] - v) * f) * (1 - 4 / 15));
    return 1.05 / (luminancia(rgb) + .05);
  });
  results.push({ check: "contraste-branco-gradiente-escurecido", minimo: Math.min(...contraste), passou: Math.min(...contraste) >= 4.5 });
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
  if (results.some((r) => r.overflow || r.passou === false || r.violations?.length)) process.exitCode = 1;
} finally {
  await browser?.close();
  try { process.kill(-server.pid, "SIGTERM"); } catch {}
  await new Promise((resolve) => api.close(resolve));
}
