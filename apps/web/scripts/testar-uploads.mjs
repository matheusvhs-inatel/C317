import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { createServer } from "node:net";
import { chromium } from "playwright-core";
import AxeBuilder from "@axe-core/playwright";
const WEB="http://127.0.0.1:3019", API="http://127.0.0.1:8124";
const root=new URL("../", import.meta.url).pathname;
const output=new URL("../../../docs/evidencias/admin-31/",import.meta.url).pathname;
await mkdir(output,{recursive:true});
const children=[];
const start=(cmd,args,opts={})=>{const p=spawn(cmd,args,{cwd:root,stdio:["ignore","pipe","pipe"],...opts});children.push(p);p.stdout.on("data",()=>{});p.stderr.on("data",b=>process.stderr.write(b));return p;};
async function portaLivre(port){
  const server=createServer();
  await new Promise((resolve,reject)=>{server.once("error",reject);server.listen(port,"127.0.0.1",resolve);});
  await new Promise((resolve,reject)=>server.close(erro=>erro?reject(erro):resolve()));
}
async function build(env){
  const child=start("npm",["run","build"],{env});
  await new Promise((resolve,reject)=>{
    child.once("error",reject);
    child.once("exit",(code,signal)=>code===0?resolve():reject(Error(`Build isolado falhou: ${code??signal}`)));
  });
}
async function wait(url){for(let i=0;i<120;i++){try{if((await fetch(url)).ok)return;}catch{}await new Promise(r=>setTimeout(r,500));}throw Error("Servidor não iniciou: "+url);}
let browser;
try {
  await Promise.all([portaLivre(8124),portaLivre(3019)]);
  // NEXT_PUBLIC_* é fixado no bundle, não no npm start.
  const env={...process.env,NEXT_PUBLIC_API_URL:API};
  await build(env);
  start(process.env.TEST_PYTHON??"../api/.venv/bin/python",["scripts/api_teste.py","--porta","8124","--cors",WEB]);
  start("npm",["run","start","--","--hostname","127.0.0.1","--port","3019"],{env});
  await Promise.all([wait(API+"/health"),wait(WEB+"/admin/login")]);
  assert.deepEqual(await (await fetch(API+"/_teste/identidade")).json(),{identidade:"c317-relatorios-e2e"});
  browser=await chromium.launch({executablePath:process.env.CHROME_PATH??"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",headless:true});
  const context=await browser.newContext({viewport:{width:1365,height:900}});
  await context.route("**/api/v1/**",route=>new URL(route.request().url()).origin===API?route.continue():route.abort("blockedbyclient"));
  const page=await context.newPage();
  await page.goto(WEB+"/admin/login");
  await page.getByLabel("E-mail").fill("editor.e2e@example.org");
  await page.getByLabel("Senha",{exact:true}).fill("senha-do-e2e-local");
  await page.getByRole("button",{name:"Entrar no sistema",exact:true}).click();
  await page.waitForURL(WEB+"/admin");
  await page.getByRole("link",{name:/Planilhas e publicação/}).click();
  await page.getByText("Nenhuma planilha enviada.").waitFor();
  await page.getByLabel("Tipo de dado").selectOption("fluxo");
  const download=page.waitForEvent("download");
  await page.getByRole("link",{name:/Baixar modelo/}).click();
  assert.equal((await download).suggestedFilename(),"fluxo.csv");
  await page.getByLabel("Planilha CSV ou XLSX").setInputFiles({name:"fluxo-e2e.csv",mimeType:"text/csv",buffer:Buffer.from("periodo;visitantes\n2026-01;150\n2026-02;invalido\n")});
  await page.getByRole("button",{name:"Enviar para validação"}).click();
  await page.getByText(/1 linhas aceitas e 1 rejeitadas/).waitFor();
  await page.getByRole("heading",{name:"Linhas rejeitadas"}).waitFor();
  await page.getByRole("cell",{name:/visitantes inválido/}).waitFor();
  await page.reload();
  await page.getByRole("heading",{name:"fluxo-e2e.csv",exact:true}).waitFor();
  assert(await page.getByRole("button",{name:"Publicar fluxo-e2e.csv",exact:true}).isDisabled());
  await page.getByRole("button",{name:"Ver validação de fluxo-e2e.csv",exact:true}).click();
  await page.getByRole("cell",{name:/visitantes inválido/}).waitFor();
  await page.getByLabel("Tipo de dado").selectOption("fluxo");
  await page.getByLabel("Planilha CSV ou XLSX").setInputFiles({name:"outro-fluxo.csv",mimeType:"text/csv",buffer:Buffer.from("periodo;visitantes\n2026-03;25\n2026-04;-1\n")});
  let falhouListagem=false;
  const falharListagem=async route=>{
    if(route.request().method()==="GET"&&!falhouListagem){falhouListagem=true;await route.fulfill({status:503,json:{detail:"Falha simulada"}});}
    else await route.fallback();
  };
  await page.route(API+"/api/v1/admin/uploads",falharListagem);
  await page.getByRole("button",{name:"Enviar para validação"}).click();
  await page.getByRole("alert").filter({hasText:/Não foi possível carregar os uploads/}).waitFor();
  await page.getByRole("heading",{name:"outro-fluxo.csv",exact:true}).waitFor();
  await page.getByRole("cell",{name:'visitantes inválido: "-1"',exact:true}).waitFor();
  assert(falhouListagem);
  await page.unroute(API+"/api/v1/admin/uploads",falharListagem);
  await page.getByRole("button",{name:"Ver validação de fluxo-e2e.csv",exact:true}).click();
  await page.getByRole("cell",{name:'visitantes inválido: "invalido"',exact:true}).waitFor();
  await page.getByRole("button",{name:"Publicar fluxo-e2e.csv"}).click();
  await page.getByRole("button",{name:"Confirmar publicação"}).click();
  await page.getByRole("status").filter({hasText:/Disparo imediato indisponível/}).waitFor();
  assert.equal(await page.getByRole("button",{name:"Publicar fluxo-e2e.csv"}).count(),0);
  await page.reload();
  await page.getByText("Publicação solicitada; aguarde o resultado do pipeline.",{exact:true}).waitFor();
  assert.equal(await page.getByRole("button",{name:"Publicar fluxo-e2e.csv",exact:true}).count(),0);
  let liberarValidacao;
  const consultaPendente=new Promise(resolve=>{liberarValidacao=resolve;});
  await page.route(API+"/api/v1/admin/uploads/*/validacao",async route=>{
    await consultaPendente;
    const id=Number(new URL(route.request().url()).pathname.split("/").at(-2));
    await route.fulfill({json:{upload_id:id,linhas_rejeitadas:1,rejeicoes:null}});
  },{times:1});
  await page.getByRole("button",{name:"Ver validação de outro-fluxo.csv",exact:true}).click();
  await page.getByRole("status").filter({hasText:"Carregando validação"}).waitFor();
  assert(await page.getByRole("button",{name:"Publicar outro-fluxo.csv",exact:true}).isDisabled());
  liberarValidacao();
  const ciencia=page.getByRole("checkbox",{name:"Estou ciente de que os motivos de rejeição de outro-fluxo.csv não estão disponíveis.",exact:true});
  await ciencia.waitFor();
  assert(await page.getByRole("button",{name:"Publicar outro-fluxo.csv",exact:true}).isDisabled());
  await ciencia.check();
  assert(await page.getByRole("button",{name:"Publicar outro-fluxo.csv",exact:true}).isEnabled());
  await page.getByRole("button",{name:"Publicar outro-fluxo.csv",exact:true}).click();
  const outraAba=await context.newPage();
  await outraAba.goto(WEB+"/admin/uploads");
  await outraAba.getByRole("button",{name:"Ver validação de outro-fluxo.csv",exact:true}).click();
  await outraAba.getByRole("cell",{name:'visitantes inválido: "-1"',exact:true}).waitFor();
  await outraAba.getByRole("button",{name:"Publicar outro-fluxo.csv",exact:true}).click();
  await outraAba.getByRole("button",{name:"Confirmar publicação",exact:true}).click();
  await outraAba.getByRole("status").filter({hasText:/Disparo imediato indisponível/}).waitFor();
  await page.getByRole("button",{name:"Confirmar publicação",exact:true}).click();
  await page.getByRole("alert").filter({hasText:/publicação já está em andamento/}).waitFor();
  await page.getByText("Publicação solicitada; aguarde o resultado do pipeline.",{exact:true}).nth(1).waitFor();
  assert.equal(await page.getByRole("button",{name:"Publicar outro-fluxo.csv",exact:true}).count(),0);
  assert.equal(await page.getByText("Publicação solicitada; aguarde o resultado do pipeline.",{exact:true}).count(),2);
  await outraAba.close();
  await page.screenshot({path:output+"integracao-desktop.png",fullPage:true});
  const axe=await new AxeBuilder({page}).analyze();
  assert.deepEqual(axe.violations,[]);
  await page.setViewportSize({width:390,height:844});
  await page.evaluate(async()=>{window.scrollTo(0,0);await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));});
  assert.equal(await page.getByRole("banner").count(),1);
  await page.screenshot({path:output+"integracao-mobile.png",fullPage:true});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await writeFile(output+"resultado-integracao.json",JSON.stringify({api:"FastAPI real, SQLite e serviços externos simulados; bundle construído com URL isolada",upload:"CSV parcial: 1 aceita, 1 rejeitada",publicacao:"202 com fallback cron",rejeicoesAposReloadENovoEnvio:true,pendenciaAposReload:true,conflitoEntreAbas:true,modelo:true,axe:axe.violations.length,mobileSemOverflow:true},null,2)+"\n");
  console.log("Uploads: envio, rejeições persistidas, fila após reload, conflito entre abas, modelo, acessibilidade e mobile OK");
} finally {await browser?.close(); for(const p of children)p.kill("SIGTERM");}
