/**
 * E2E opcional com Chromium já instalado (sem alterar as dependências do projeto).
 * uv run --locked node scripts/smoke_workbench.mjs /caminho/playwright/index.mjs
 */
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const modulePath = process.argv[2];
if (!modulePath) throw Error("Informe o caminho de uma instalação local do Playwright.");
const { chromium } = await import(pathToFileURL(resolve(modulePath)).href);
const root = await mkdtemp(join(tmpdir(),"confere-browser-"));
const port = Number(process.env.CONFERE_SMOKE_PORT || 8766);
const base = "http://127.0.0.1:" + port;
const python = process.env.CONFERE_SMOKE_PYTHON || "python";
let server, browser;
const pause = ms => new Promise(resolve => setTimeout(resolve,ms));
try {
  server = spawn(python, [
    "-m", "confere", "iniciar", "--workspace", root, "--port", String(port),
    "--demo", "pedidos_notas"
  ], {stdio:["ignore","pipe","pipe"]});
  let output = "", failed = false;
  server.on("error",()=>{failed=true;});
  server.stdout.on("data",chunk=>{output+=chunk.toString();});
  server.stderr.resume();
  let url, token, ready=false;
  for(let i=0;i<100;i++){
    if(failed || server.exitCode!==null)throw Error("Servidor não iniciou.");
    const match=output.match(/http:\/\/127\.0\.0\.1:\d+\/setup#token=([\w-]+)/);
    if(match){
      token=match[1];url=match[0];
      try{
        const res=await fetch(base+"/api/workbench",{headers:{"X-Confere-Token":token}});
        if(res.ok && (await res.json()).state==="idle"){ready=true;break;}
      }catch{}
    }
    await pause(100);
  }
  assert.ok(ready && url && token, "A sessão local não ficou pronta.");
  browser=await chromium.launch({headless:true});
  const page=await browser.newPage({viewport:{width:1280,height:900}});
  const external=[];
  const errors=[];
  page.on("request",request=>{if(!request.url().startsWith(base+"/"))external.push(request.url());});
  page.on("pageerror",error=>errors.push(error.message));
  await page.goto(url);
  await page.getByRole("button",{name:"Validar fontes e perfil"}).click();
  await page.getByRole("heading",{name:"Confira a preparação"}).waitFor();
  const compare=page.getByRole("button",{name:"Executar conferência"});
  assert.ok(await compare.isDisabled());
  await page.setViewportSize({width:390,height:844});
  await page.getByText("Chaves e regras confirmadas no cabeçalho").waitFor();
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.equal(await page.getByText("Ignoradas na região: 3",{exact:true}).count(),2);
  await page.getByRole("checkbox").focus();
  await page.keyboard.press("Space");
  assert.ok(await compare.isEnabled());
  await compare.click();
  await page.getByRole("link",{name:"Abrir revisão dos resultados"}).click();
  await page.getByRole("heading",{name:"Conferência de dados"}).waitFor();
  await page.getByRole("button",{name:"Exportar XLSX"}).waitFor();
  await page.waitForFunction(()=>document.querySelector("#count-groups")?.textContent==="7");
  assert.ok(await page.locator("#session-mode").isVisible());
  await page.getByText("Histórico temporário",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Abrir grupo r000002"}).click();
  await page.locator("#decision").selectOption("investigate");
  await page.locator("#note").fill("Teste sintético");
  await page.locator("#save-review").click();
  await page.getByText("Decisão registrada.",{exact:true}).waitFor();
  await page.locator("#rows .decision-pill.investigate").waitFor();
  await page.keyboard.press("Escape");
  await page.waitForFunction(()=>document.activeElement?.dataset.group==="r000002");
  await page.setViewportSize({width:1280,height:900});
  const download=page.waitForEvent("download");
  await page.getByRole("button",{name:"Exportar XLSX"}).click();
  const file=await download;
  assert.equal(file.suggestedFilename(),"confere-relatorio.xlsx");
  const saved=await file.path();
  assert.ok(saved && !(await file.failure()));
  execFileSync(python, ["-c", `
import sys
from io import BytesIO
from pathlib import Path
from openpyxl import load_workbook
book=load_workbook(BytesIO(Path(sys.argv[1]).read_bytes()), read_only=True)
assert len(book.sheetnames)==7
assert len(list(book["Grupos"].values))==8
row=list(book["Revisões"].values)[1]
assert row[1]=="r000002" and row[-2:]==("investigate","Teste sintético")
assert list(book["Verificações"].values)[2][6]=="25.00"
book.close()
`,saved]);
  assert.equal((await fetch(base+"/api/summary")).status,401);
  assert.deepEqual(external,[]);
  assert.deepEqual(errors,[]);
  console.log("E2E OK: confirmação, mobile, revisão, exportação, sessão e ausência de rede externa.");
}finally{
  await browser?.close();
  if(server?.pid && server.exitCode===null && server.signalCode===null){
    const exited=once(server,"exit").catch(()=>{});
    server.kill("SIGINT");
    await Promise.race([exited,pause(5000)]);
    if(server.exitCode===null && server.signalCode===null){server.kill("SIGKILL");await Promise.race([exited,pause(3000)]);}
  }
  await rm(root,{recursive:true,force:true});
}
