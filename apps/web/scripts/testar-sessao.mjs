import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { chromium } from "playwright-core";
import { mkdir,writeFile } from "node:fs/promises";
const WEB="http://127.0.0.1:3020",API="http://127.0.0.1:8125";
const root=new URL("../",import.meta.url).pathname,children=[];
const start=(cmd,args,opts={})=>{const p=spawn(cmd,args,{cwd:root,stdio:["ignore","pipe","pipe"],...opts});children.push(p);p.stdout.on("data",()=>{});p.stderr.on("data",b=>process.stderr.write(b));};
async function wait(url){for(let i=0;i<120;i++){try{if((await fetch(url)).ok)return;}catch{}await new Promise(r=>setTimeout(r,500));}throw Error("Servidor indisponível");}
let browser;
try{
 start(process.env.TEST_PYTHON??"../api/.venv/bin/python",["scripts/api_teste.py","--porta","8125","--cors",WEB]);
 start("npm",["run","start","--","--hostname","127.0.0.1","--port","3020"]);
 await Promise.all([wait(API+"/health"),wait(WEB+"/admin/login")]);
 browser=await chromium.launch({executablePath:process.env.CHROME_PATH??"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",headless:true});
 const context=await browser.newContext(); const page=await context.newPage();await page.clock.install();
 const login=async()=>{await page.goto(WEB+"/admin/login");await page.getByLabel("E-mail").fill("editor.e2e@example.org");await page.getByLabel("Senha",{exact:true}).fill("senha-do-e2e-local");await page.getByRole("button",{name:"Entrar no sistema"}).click();await page.waitForURL(WEB+"/admin");};
 const storageVazio=async()=>assert(await page.evaluate(()=>!sessionStorage.getItem("obs-turismo:sessao-admin")&&!localStorage.getItem("obs-turismo:sessao-admin")));
 const usuario=async(changes)=>{assert((await fetch(API+"/_teste/usuario",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:"editor.e2e@example.org",...changes})})).ok);};
 await login(); await storageVazio();
 await page.reload();await page.waitForURL(WEB+"/admin/login");
 await login(); await page.getByRole("button",{name:"Sair",exact:true}).click();await page.waitForURL(WEB+"/admin/login"); await storageVazio();
 await login();await usuario({papel:"leitor"});
 await page.getByRole("link",{name:"Auditoria",exact:true}).click();
 await page.getByText("Sua conta não tem permissão para consultar a auditoria.").waitFor();
 assert(page.url().endsWith("/admin/auditoria"));await storageVazio();
 await usuario({papel:"editor",ativo:false});
 await page.getByRole("button",{name:/Tentar novamente/}).click();await page.waitForURL(/admin\/login\?motivo=expirada/);await storageVazio();
 await usuario({ativo:true});await login();
 await page.clock.fastForward(31*60*1000);await page.waitForURL(/admin\/login\?motivo=expirada/);await storageVazio();
 const out=new URL("../../../docs/evidencias/seguranca-103/",import.meta.url).pathname;await mkdir(out,{recursive:true});await writeFile(out+"sessao.json",JSON.stringify({semPersistencia:true,reloadEncerra:true,logout:true,resposta401Encerra:true,resposta403Preserva:true,expiracao:true},null,2)+"\n");
 console.log("Sessão em memória: armazenamento, reload, logout, 401, 403 e expiração OK");
}finally{await browser?.close();for(const p of children)p.kill("SIGTERM");}
