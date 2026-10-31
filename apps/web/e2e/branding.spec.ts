import type { Locator, Page, TestInfo } from "@playwright/test";
import { test, expect } from "./fixtures";

const LOGO_HOME = /Observatório do Turismo de Santa Rita do Sapucaí/;
const MARCAS = [
  "Prefeitura de Santa Rita do Sapucaí",
  "Secretaria Municipal de Cultura, Esporte, Lazer e Turismo",
  "Conselho Municipal de Turismo de Santa Rita do Sapucaí",
  "Circuito Turístico Caminhos da Mantiqueira",
  "Minas Gerais",
];
const VIEWPORTS = [
  { nome: "desktop", width: 1440, height: 1000 },
  { nome: "mobile", width: 320, height: 800 },
];
const BRAND_ASSETS = [
  "/brand/observatorio.png",
  "/brand/prefeitura.png",
  "/brand/smcelt.png",
  "/brand/comtur.png",
  "/brand/circuito-mantiqueira.png",
  "/brand/minas-gerais.png",
];

async function imagens_integras(imagens: Locator[]) {
  for (const imagem of imagens) {
    await imagem.scrollIntoViewIfNeeded();
    await expect(imagem).toHaveJSProperty("complete", true);
    // naturalWidth/Height de candidato srcset é normalizado pela densidade e arredondado
    // para inteiro; os atributos width/height trazem as dimensões reais do arquivo.
    const medida = await imagem.evaluate((el: HTMLImageElement) => ({
      completa: el.complete,
      natural_w: el.naturalWidth,
      natural_h: el.naturalHeight,
      decl_w: Number(el.getAttribute("width")),
      decl_h: Number(el.getAttribute("height")),
      render_w: el.getBoundingClientRect().width,
      render_h: el.getBoundingClientRect().height,
    }));
    expect(medida.completa, `falhou ao carregar ${await imagem.getAttribute("src")}`).toBe(true);
    expect(medida.natural_w).toBeGreaterThan(0);
    expect(medida.decl_w).toBeGreaterThan(0);
    expect(medida.decl_h).toBeGreaterThan(0);
    expect(Math.abs(medida.render_w / medida.render_h - medida.decl_w / medida.decl_h)
      / (medida.decl_w / medida.decl_h)).toBeLessThanOrEqual(0.03);
  }
}

async function conferir_header_e_faixa(page: Page, test_info: TestInfo, vp: (typeof VIEWPORTS)[number]) {
  const link_logo = page.locator(".site-header").getByRole("link", { name: LOGO_HOME });
  await expect(link_logo).toHaveAttribute("href", "/");
  await expect(link_logo).toHaveAccessibleName(/página inicial$/);
  const logo = link_logo.getByRole("img", { name: LOGO_HOME });
  await expect(logo).toBeVisible();

  const desktop = vp.width >= 768;
  const box = await logo.boundingBox();
  expect(Math.abs(box!.width - (desktop ? 210 : 180)), "escala do logo no cabeçalho").toBeLessThanOrEqual(1);
  expect(box!.height, "altura do logo no cabeçalho").toBeLessThanOrEqual(desktop ? 74 : 63);
  const identity_row = await page.locator(".identity-row").boundingBox();
  expect(identity_row!.height, "altura da linha de identidade").toBeLessThanOrEqual(desktop ? 110 : 96);

  const faixa = page.getByRole("region", { name: "APOIO:" });
  await expect(faixa).toBeVisible();
  await expect(faixa.locator("img")).toHaveCount(MARCAS.length);
  for (const alt of MARCAS) await expect(faixa.getByRole("img", { name: alt, exact: true })).toHaveCount(1);

  if (!desktop) {
    const faixa_box = await faixa.boundingBox();
    expect(faixa_box!.height, "altura da faixa de apoio no mobile").toBeLessThanOrEqual(230);
    for (const imagem of await faixa.locator("img").all()) {
      const logo_box = await imagem.boundingBox();
      expect(logo_box!.height, "altura de cada logo na faixa mobile").toBeLessThanOrEqual(65);
    }
  }
  await imagens_integras([logo, ...(await faixa.locator("img").all())]);

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow, "a página não pode rolar na horizontal").toBeLessThanOrEqual(0);

  const header_png = test_info.outputPath("header.png");
  const faixa_png = test_info.outputPath("faixa.png");
  await page.locator(".site-header").screenshot({ path: header_png });
  await faixa.screenshot({ path: faixa_png });
  await test_info.attach("Cabeçalho", { path: header_png });
  await test_info.attach("Faixa de apoio", { path: faixa_png });
  return link_logo;
}

for (const vp of VIEWPORTS) {
  test.describe(`identidade visual — viewport ${vp.nome} (${vp.width}x${vp.height})`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height } });

    test("logo do Observatório no cabeçalho e faixa de apoio no rodapé", async ({ page }, test_info) => {
      await page.goto("/sobre");
      await conferir_header_e_faixa(page, test_info, vp);
      const sobre_png = test_info.outputPath("sobre-full.png");
      await page.screenshot({ path: sobre_png, fullPage: true });
      await test_info.attach(`Sobre ${vp.nome}`, { path: sobre_png });
    });

    test("o logo leva à página inicial e a navegação pública continua disponível", async ({ page }, test_info) => {
      await page.goto("/sobre");
      const link_logo = page.locator(".site-header").getByRole("link", { name: LOGO_HOME });
      await link_logo.click();
      await expect(page).toHaveURL("/");
      if (vp.width >= 768) {
        const nav = page.locator(".desktop-navigation");
        await expect(nav).toBeVisible();
        await expect(nav.getByRole("link", { name: "Séries históricas" })).toBeVisible();
      } else {
        const nav = page.locator(".mobile-navigation");
        await expect(nav).toBeVisible();
        await expect(nav.getByRole("link", { name: "Painel", exact: true })).toBeVisible();
      }
      if (vp.nome === "desktop") {
        const home_png = test_info.outputPath("home-desktop.png");
        await page.screenshot({ path: home_png, fullPage: true });
        await test_info.attach("Home desktop", { path: home_png });
      }
    });
  });
}

test.describe("identidade visual — PWA offline", () => {
  test.use({ serviceWorkers: "allow" });

  test("mantém as marcas disponíveis no fallback offline", async ({ page, context }) => {
    await page.goto("/sobre");
    const sources = await page.locator(".site-header img, .brand-strip img").evaluateAll(
      (images: HTMLImageElement[]) => images.map((image) => new URL(image.src).pathname),
    );
    expect(sources, "as marcas usam URLs locais que o service worker consegue armazenar").toEqual(BRAND_ASSETS);

    await page.evaluate(() => navigator.serviceWorker.ready.then(() => true));
    await page.waitForFunction(() => navigator.serviceWorker.controller !== null);
    const precached = await page.evaluate(async (assets) => {
      const cacheName = (await caches.keys()).find((key) => key.startsWith("obs-turismo-"));
      const requests = cacheName ? await (await caches.open(cacheName)).keys() : [];
      const cachedPaths = requests.map((request) => new URL(request.url).pathname);
      return assets.filter((asset) => !cachedPaths.includes(asset));
    }, BRAND_ASSETS);
    expect(precached, "todas as marcas entram no pré-cache").toEqual([]);

    await context.setOffline(true);
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Você está sem conexão" })).toBeVisible();
    const offlineLoads = await page.evaluate(async (assets) => Promise.all(
      assets.map(async (asset) => {
        const response = await fetch(asset, { cache: "reload" });
        return response.ok && (response.headers.get("content-type") ?? "").startsWith("image/");
      }),
    ), BRAND_ASSETS);
    expect(offlineLoads, "todas as marcas respondem pelo cache sem conexão").toEqual(BRAND_ASSETS.map(() => true));

    const logo = page.locator(".site-logo");
    await expect(logo).toBeVisible();
    await expect(logo).toHaveJSProperty("complete", true);
    expect(await logo.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
  });
});
