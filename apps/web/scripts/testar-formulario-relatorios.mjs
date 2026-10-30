/**
 * E2E local do formulário de relatórios (#35): navegador real contra a API
 * FastAPI de verdade (api_teste.py — SQLite em memória + Storage stub).
 * Nunca usa banco, Storage, credenciais ou rede compartilhados.
 *
 * Uso (a partir de apps/web): node scripts/testar-formulario-relatorios.mjs
 * Saídas: screenshots + resultado-integracao.json em docs/evidencias/admin-35.
 */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { access, mkdir, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const root = fileURLToPath(new URL("../", import.meta.url));
const saida = fileURLToPath(new URL("../../../docs/evidencias/admin-35/", import.meta.url));
const chrome = process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const API = "http://127.0.0.1:8123";
const WEB = "http://127.0.0.1:3018";
const EMAIL = "editor.e2e@example.org";
const SENHA = "senha-do-e2e-local";
const PDF = "/tmp/c317-rel-e2e/valido.pdf";
const PDF_RUIM = "/tmp/c317-rel-e2e/conteudo-ruim.pdf";
// A API de teste fica no ar entre execuções; cada run usa números exclusivos.
const N0 = Math.floor(Math.random() * 2_000_000_000) + 1;

await access(chrome);
await mkdir(saida, { recursive: true });

const apiLog = [];
const webLog = [];
const filhos = [];

async function responde(url) {
  try {
    return (await fetch(url)).ok;
  } catch {
    return false;
  }
}

// Reutiliza servidores já no ar (API em 8123, web em 3018); senão sobe os dois.
if (!(await responde(`${API}/health`))) {
  const api = spawn(
    process.env.TEST_PYTHON ?? fileURLToPath(new URL("../../../apps/api/.venv/bin/python", import.meta.url)),
    [fileURLToPath(new URL("./api_teste.py", import.meta.url)), "--porta", "8123", "--cors", WEB],
    { stdio: ["ignore", "pipe", "pipe"] },
  );
  api.stdout.on("data", (b) => apiLog.push(b.toString()));
  api.stderr.on("data", (b) => apiLog.push(b.toString()));
  filhos.push(api);
}
if (!(await responde(`${WEB}/admin/login`))) {
  const web = spawn("npm", ["run", "dev", "--", "--hostname", "127.0.0.1", "--port", "3018"], {
    cwd: root,
    env: { ...process.env, NEXT_PUBLIC_API_URL: API },
    stdio: ["ignore", "pipe", "pipe"],
  });
  web.stdout.on("data", (b) => webLog.push(b.toString()));
  web.stderr.on("data", (b) => webLog.push(b.toString()));
  filhos.push(web);
}

const resultados = [];
function ok(nome, detalhe = "") {
  resultados.push({ teste: nome, resultado: "passou", detalhe });
  console.log(`ok - ${nome}${detalhe ? ` (${detalhe})` : ""}`);
}

async function submeter(page) {
  // Espera o formulário voltar ao estado pronto (enviando=false) antes de clicar.
  await page
    .getByRole("button", { name: "Enviar relatório para publicação" })
    .waitFor();
  await page.getByRole("button", { name: "Enviar relatório" }).click();
}

async function alertaCom(page, trecho) {
  // Espera o alerta mostrar o texto desta tentativa, nunca um aviso antigo.
  await page.waitForFunction(
    (fonte) => new RegExp(fonte).test(document.querySelector('p[role="alert"]')?.textContent ?? ""),
    trecho.source,
  );
  return page.locator('p[role="alert"]');
}

async function shot(page, nome) {
  // Esconde só na captura o overlay de dev do Next; a aplicação não muda.
  await page.addStyleTag({ content: "nextjs-portal{display:none!important}" });
  await page.screenshot({ path: `${saida}${nome}`, fullPage: true });
}

async function esperar(url, tentativas = 160) {
  for (let n = 0; ; n++) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {}
    if (n === tentativas) throw new Error(`Servidor não respondeu em ${url}\nAPI:\n${apiLog.join("")}\nWEB:\n${webLog.join("")}`);
    await new Promise((r) => setTimeout(r, 250));
  }
}

async function entrar(page) {
  await page.goto(`${WEB}/admin/login`);
  await page.getByLabel("E-mail institucional").fill(EMAIL);
  await page.getByLabel("Senha", { exact: true }).fill(SENHA);
  await page.getByRole("button", { name: "Entrar no sistema" }).click();
  await page.waitForURL(`${WEB}/admin`);
}

async function preencher(page, { numero = String(N0), ano = "2026", titulo = "Relatório E2E", resumo = "Resumo de teste", temas = "turismo, TURISMO, eventos", arquivo = PDF } = {}) {
  await page.getByLabel("Número").fill(numero);
  await page.getByLabel("Ano").fill(ano);
  await page.getByLabel("Título").fill(titulo);
  await page.getByLabel("Resumo (opcional)").fill(resumo);
  await page.getByLabel("Temas (opcional)").fill(temas);
  await page.getByLabel("Arquivo PDF").setInputFiles(arquivo);
}

let browser;
try {
  await esperar(`${API}/health`);
  // Fingerprint: só segue com credenciais/mutações se a API for o sandbox do E2E.
  const identidade = await (await fetch(`${API}/_teste/identidade`)).json();
  assert.equal(identidade.identidade, "c317-relatorios-e2e", "API em 8123 não é o sandbox do E2E");
  await esperar(`${WEB}/admin/login`);
  browser = await chromium.launch({ executablePath: chrome, headless: true });
  const contexto = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const page = await contexto.newPage();

  // 1) Acesso anônimo é redirecionado ao login pela guarda do painel.
  await page.goto(`${WEB}/admin/relatorios`);
  await page.waitForURL(/\/admin\/login/);
  ok("anônimo redirecionado", page.url());

  // 2) Login real (JWT Argon2 na API SQLite) e navegação pelo card e pelo link do shell.
  await entrar(page);
  ok("login real", page.url());
  const card = page.getByRole("link", { name: /Relatórios em PDF/ });
  assert.equal(await card.getAttribute("href"), "/admin/relatorios");
  await card.click();
  await page.waitForURL(`${WEB}/admin/relatorios`);
  ok("card da home abre a página");
  await page.getByRole("link", { name: "Início", exact: true }).click();
  await page.getByRole("link", { name: "Relatórios", exact: true }).click();
  await page.waitForURL(`${WEB}/admin/relatorios`);
  assert.equal(await page.getByRole("link", { name: "Relatórios", exact: true }).getAttribute("aria-current"), "page");
  ok("navegação do shell");

  // 3) Envio real multipart com Authorization; temas deduplicados ignorando caixa.
  let captura;
  await page.route("**/api/v1/admin/relatorios", async (route) => {
    captura = { headers: route.request().headers(), corpo: route.request().postData() ?? "" };
    await route.fallback();
  });
  await preencher(page);
  await page.getByRole("button", { name: "Enviar relatório para publicação" }).click();
  await page.getByRole("status").waitFor();
  assert.match(captura.headers.authorization ?? "", /^Bearer .+/);
  assert.match(captura.corpo, /name="tags"[\s\S]*?\["turismo","eventos"\]/);
  assert.match(await page.getByRole("status").innerText(), /recebido/i);
  assert.equal(await page.getByLabel("Número").inputValue(), "");
  ok("envio real 201 + dedup + reset", "Bearer presente no POST");
  await page.unroute("**/api/v1/admin/relatorios");
  await shot(page, "integracao-desktop-sucesso.png");

  // 4) Duplo clique dispara uma única requisição: a resposta é atrasada para
  // garantir que o segundo clique caia dentro da janela de `enviando`.
  let chamadas = 0;
  await page.route("**/api/v1/admin/relatorios", async (route) => {
    chamadas += 1;
    await new Promise((r) => setTimeout(r, 600));
    await route.fallback();
  });
  await preencher(page, { numero: String(N0 + 1) });
  const botao = page.getByRole("button", { name: "Enviar relatório para publicação" });
  const resposta = page.waitForResponse(
    (r) => r.url().includes("/admin/relatorios") && r.request().method() === "POST",
  );
  await botao.click();
  await page.waitForTimeout(200);
  await botao.click({ force: true }).catch(() => {});
  assert.equal((await resposta).status(), 201);
  await page.waitForTimeout(300);
  assert.equal(chamadas, 1);
  ok("duplo clique = 1 POST");
  await page.unroute("**/api/v1/admin/relatorios");

  // 5) Validações do cliente: limites rejeitam antes da rede e limpam o
  // aviso de sucesso anterior. maxLength barra a digitação; os excessos são
  // injetados programaticamente (form não controlado lê o valor do DOM).
  let envios = 0;
  await page.route("**/api/v1/admin/relatorios", async (route) => {
    envios += 1;
    await route.fallback();
  });
  // Sucesso fresco para provar que a próxima tentativa limpa o aviso anterior.
  await preencher(page, { numero: String(N0 + 2) });
  await submeter(page);
  await page.locator('p[role="status"]').waitFor();
  assert.equal(envios, 1);
  await preencher(page, { numero: "3000000000" });
  await submeter(page);
  const alerta = await alertaCom(page, /2147483647/);
  assert.equal(await alerta.evaluate((el) => el === document.activeElement), true);
  assert.equal(await page.locator('p[role="status"]').count(), 0);
  assert.equal(envios, 1);
  ok("número acima do máximo barra, foca o alerta e limpa sucesso");

  await page.getByLabel("Título").evaluate((el, v) => { el.value = v; }, "   ");
  await submeter(page);
  await alertaCom(page, /título/i);
  await page.getByLabel("Título").evaluate((el, v) => { el.value = v; }, "x".repeat(251));
  await submeter(page);
  await alertaCom(page, /250 caracteres/);
  ok("título vazio ou com 251 caracteres barra");

  await preencher(page, { numero: String(N0 + 4), titulo: "Relatório E2E" });
  await page.getByLabel("Resumo (opcional)").evaluate((el, v) => { el.value = v; }, "y".repeat(5001));
  await submeter(page);
  await alertaCom(page, /5000 caracteres/);
  await page.getByLabel("Resumo (opcional)").fill("Resumo de teste");
  await page.getByLabel("Temas (opcional)").fill("z".repeat(81));
  await submeter(page);
  await alertaCom(page, /80 caracteres/);
  ok("resumo com 5001 e tema com 81 caracteres barram");

  await preencher(page, { numero: String(N0 + 3), temas: Array.from({ length: 21 }, (_, i) => `tema${i}`).join(",") });
  await submeter(page);
  await alertaCom(page, /20 temas/);
  assert.equal(envios, 1);
  ok("mais de 20 temas barra no cliente");
  await page.unroute("**/api/v1/admin/relatorios");

  // 6) Erros reais do servidor preservam campos e arquivo.
  const preservado = async (numero) =>
    (await page.getByLabel("Número").inputValue()) === numero &&
    (await page.getByLabel("Título").inputValue()) === "Relatório E2E" &&
    (await page.getByLabel("Arquivo PDF").evaluate((el) => el.files.length)) === 1;
  await preencher(page); // mesmo número/ano do 1º envio: 409 real
  await submeter(page);
  await alertaCom(page, /número e ano/);
  assert.ok(await preservado(String(N0)));
  ok("409 real preserva formulário");

  await fetch(`${API}/_teste/limite`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ bytes: 64 }) });
  await submeter(page);
  await alertaCom(page, /tamanho permitido/);
  assert.ok(await preservado(String(N0)));
  await fetch(`${API}/_teste/limite`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ bytes: 10485760 }) });
  ok("413 real (limite do servidor) preserva formulário");

  await preencher(page, { numero: String(N0 + 3), arquivo: PDF_RUIM });
  await submeter(page);
  await alertaCom(page, /PDF válido/i);
  assert.ok(await preservado(String(N0 + 3)));
  ok("415 real (conteúdo inválido) preserva formulário");

  // 7) Falhas adicionais via stub de rota (único uso de mock): 422 e 503.
  for (const [status, trecho] of [[422, /metadados/], [503, /indisponível/i]]) {
    await page.route("**/api/v1/admin/relatorios", (route) =>
      route.fulfill({ status, contentType: "application/json", body: status === 422 ? '{"detail":[{"loc":["body"],"msg":"x","type":"value_error"}]}' : '{"detail":"x"}' }),
    );
    await submeter(page);
    await alertaCom(page, trecho);
    assert.ok(await preservado(String(N0 + 3)));
    await page.unroute("**/api/v1/admin/relatorios");
    ok(`${status} stub preserva formulário`);
  }

  // 8) 401 real: usuário desativado no banco → a API recusa o token e a guarda
  // redireciona ao login com o aviso de sessão expirada.
  await fetch(`${API}/_teste/usuario`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email: EMAIL, ativo: false }) });
  await submeter(page);
  await page.waitForURL(/\/admin\/login\?motivo=expirada/, { timeout: 15000 });
  assert.equal(await page.evaluate(() => window.sessionStorage.getItem("obs-turismo:sessao-admin")), null);
  ok("401 real encerra sessão e redireciona", page.url());
  await shot(page, "integracao-erro-sessao.png");
  await fetch(`${API}/_teste/usuario`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email: EMAIL, ativo: true }) });

  // 9) 403 real: papel rebaixado no banco → permissão insuficiente, sessão preservada.
  await entrar(page);
  await page.getByRole("link", { name: "Relatórios", exact: true }).click();
  await fetch(`${API}/_teste/usuario`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email: EMAIL, papel: "leitor" }) });
  await preencher(page, { numero: String(N0 + 4) });
  await submeter(page);
  await alertaCom(page, /permissão/i);
  assert.ok(page.url().includes("/admin/relatorios"));
  assert.equal(await page.evaluate(() => window.sessionStorage.getItem("obs-turismo:sessao-admin")), null);
  ok("403 real mantém sessão e mostra permissão");
  await fetch(`${API}/_teste/usuario`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email: EMAIL, papel: "editor" }) });

  // 10) Mobile 390 px: sem overflow horizontal e nomes acessíveis nos controles.
  const mobile = await contexto.newPage();
  await mobile.setViewportSize({ width: 390, height: 844 });
  await entrar(mobile);
  await mobile.getByRole("link", { name: "Relatórios", exact: true }).click();
  const overflow = await mobile.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(overflow <= 0, `overflow horizontal: ${overflow}px`);
  // axe-core não está no cache local (sem rede); conferimos nome acessível dos
  // controles diretamente: todo input/textarea/button precisa de label ou aria-*.
  const semNome = await mobile.evaluate(() =>
    [...document.querySelectorAll("#conteudo input, #conteudo textarea, #conteudo button")].filter(
      (el) =>
        !el.textContent.trim() &&
        !el.closest("label") &&
        !el.getAttribute("aria-label") &&
        !el.getAttribute("aria-labelledby") &&
        !(el.id && document.querySelector(`label[for="${el.id}"]`)),
    ).length,
  );
  assert.equal(semNome, 0, "controle sem nome acessível");
  await shot(mobile, "integracao-mobile.png");
  ok("mobile 390px sem overflow + labels", `${semNome} controles sem nome`);

  await writeFile(
    `${saida}resultado-integracao.json`,
    JSON.stringify({ data: new Date().toISOString(), api: "FastAPI real + SQLite memória + Storage stub", web: WEB, resultados }, null, 2),
  );
  console.log(`\n${resultados.length} verificações passaram.`);
} finally {
  for (const proc of filhos) {
    try {
      proc.kill("SIGTERM");
    } catch {}
  }
  if (browser) await browser.close();
  await writeFile("/tmp/c317-pr88-web.log", webLog.join("")).catch(() => {});
  await writeFile("/tmp/c317-pr88-api.log", apiLog.join("")).catch(() => {});
}
