import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash, randomBytes } from "node:crypto";
import { pathToFileURL } from "node:url";
import worker from "./dist/worker.mjs";
const { chromium } = await import(pathToFileURL(process.argv[2]).href);
import { createServer } from "node:https";
import { readFileSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
const browser = await chromium.launch();
const dir = mkdtempSync(join(tmpdir(), "confere-tls-"));
let server;
try {
  const key = join(dir, "key.pem"),
    cert = join(dir, "cert.pem");
  execFileSync(
    "openssl",
    [
      "req",
      "-x509",
      "-newkey",
      "rsa:2048",
      "-nodes",
      "-days",
      "1",
      "-subj",
      "/CN=localhost",
      "-keyout",
      key,
      "-out",
      cert,
    ],
    { stdio: "ignore" },
  );
  const page = await browser.newPage({
    viewport: { width: 390, height: 840 },
    ignoreHTTPSErrors: true,
  });
  page.setDefaultTimeout(8000);
  const errors = [];
  const code = randomBytes(32).toString("base64url");
  const env = {
    ACCESS_0: createHash("sha256").update(code).digest("hex"),
    ACCESS_1: "disabled",
    SESSION_KEY: randomBytes(32).toString("hex"),
  };
  let requests = 0;
  server = createServer(
    { key: readFileSync(key), cert: readFileSync(cert) },
    async (req, res) => {
      requests++;
      const chunks = [];
      for await (const chunk of req) chunks.push(chunk);
      const response = await worker.fetch(
        new Request(origin + req.url, {
          method: req.method,
          headers: req.headers,
          body: chunks.length ? Buffer.concat(chunks) : undefined,
        }),
        env,
      );
      res.writeHead(response.status, Object.fromEntries(response.headers));
      res.end(await response.text());
    },
  );
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  env.HOST = "127.0.0.1:" + server.address().port;
  const origin = "https://" + env.HOST;
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route("**/*", (route) => {
    if (
      route
        .request()
        .url()
        .startsWith(origin + "/")
    )
      return route.continue();
    errors.push("Rede inesperada");
    return route.abort();
  });
  const click = (selector) => page.locator(selector).click();
  await page.goto(origin);
  await page.fill("#codigo", "invalido");
  await click("button.primary");
  await page.locator("#error").waitFor();
  await page.fill("#codigo", code);
  await click("button.primary");
  await page.locator("#orders").waitFor();
  for (const scenario of ["orders", "stock", "xlsx", "csv"]) {
    await page.goto(origin);
    const count = requests;
    if (scenario === "xlsx" || scenario === "csv") {
      const inputs = page.locator("input[type=file]");
      const excel = scenario === "xlsx";
      for (const [i, name] of ["pedidos", "notas"].entries()) {
        await inputs
          .nth(i)
          .setInputFiles(
            excel
              ? "data/examples/pedidos_notas_" + name + ".xlsx"
              : "examples/pedidos_notas/" + name + ".csv",
          );
        if (excel) await page.locator(".header-row").nth(i).fill("3");
      }
      await click("#next");
    } else await click("#" + scenario);
    await click("#confirm");
    await click("#compare");
    assert.equal(
      await page.locator("#list tr").count(),
      scenario === "stock" ? 6 : 7,
    );
    assert.equal(await page.locator("#list .matched").count(), 2);
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await page.locator("#list .divergent button").first().click();
    if (scenario !== "stock")
      assert.match(await page.locator("#evidence").innerText(), /B − A = 25/);
    await page.selectOption("#decision", "Investigar");
    await page.fill("#note", "=1+1");
    await click("#save .primary");
    await page.locator("#detail").waitFor({ state: "hidden" });
    await page.selectOption("#filter", "matched");
    assert.equal(await page.locator("#list tr").count(), 2);
    const download = page.waitForEvent("download");
    await click("#export");
    assert.equal(await page.locator("#error").isVisible(), false);
    const file = await (await download).path();
    execFileSync("python", [
      "-c",
      `import openpyxl,sys
with open(sys.argv[1],"rb") as f:
 s=openpyxl.load_workbook(f).active
 assert s.max_row==int(sys.argv[2])
 assert s["B2"].value.startswith("00")
 assert any(c.value=="=1+1" and c.data_type=="s" for c in s["E"])`,
      file,
      scenario === "stock" ? "11" : "14",
    ]);
    assert.equal(requests, count);
    assert.deepEqual(errors, []);
    console.log("Chromium privado OK", scenario);
  }
  // Workbook with multiple visible worksheets, non-active filter and numeric cells.
  execFileSync("python", [
    "-c",
    `
from openpyxl import Workbook
from openpyxl.worksheet.filters import FilterColumn, Filters
from pathlib import Path
base=Path("data/examples")
for name,size in [("multi-a",4),("multi-b",4),("multi-large",990)]:
    book=Workbook()
    summary=book.active
    summary.title="Resumo"
    summary.merge_cells("A1:B1")
    summary["A2"]="=1+1"
    sheet=book.create_sheet("Pedidos" if name!="multi-b" else "Notas Fiscais")
    sheet.append(["Pedido","Fornecedor","Quantidade","Valor"])
    for n in range(1,size+1):
        sheet.append([str(n).zfill(4),"Exemplo",n, n*100+(25 if name=="multi-b" and n==2 else 0)])
    sheet.auto_filter.ref=sheet.dimensions
    hidden=book.create_sheet("Oculta")
    hidden.sheet_state="hidden"
    filtered=book.create_sheet("Filtro ativo")
    filtered.append(["Código","Valor"])
    filtered.append(["001",1])
    filtered.auto_filter.ref=filtered.dimensions
    filtered.auto_filter.filterColumn.append(FilterColumn(colId=0,filters=Filters(filter=["001"])))
    book.save(base/(name+".xlsx"))
`,
  ]);
  await page.goto(origin);
  const fileInputs = page.locator("input[type=file]");
  const sheetChoices = page.locator("select.sheet");
  await fileInputs.nth(0).setInputFiles("data/examples/multi-a.xlsx");
  await fileInputs.nth(1).setInputFiles("data/examples/multi-b.xlsx");
  await sheetChoices
    .nth(0)
    .locator("option")
    .filter({ hasText: "Filtro ativo" })
    .waitFor({ state: "attached" });
  assert.equal(await page.locator("#next").isEnabled(), false);
  assert.equal(
    await sheetChoices
      .nth(0)
      .locator("option")
      .allTextContents()
      .then((v) => v.includes("Oculta")),
    false,
  );
  await sheetChoices.nth(0).selectOption({ label: "Resumo" });
  assert.equal(await page.locator("#next").isEnabled(), false);
  assert.match(
    await page.locator(".feedback").first().innerText(),
    /mescladas/,
  );
  await sheetChoices.nth(0).selectOption({ label: "Filtro ativo" });
  assert.equal(await page.locator("#next").isEnabled(), false);
  assert.match(
    await page.locator(".feedback").first().innerText(),
    /filtros ativos/,
  );
  await sheetChoices.nth(0).selectOption({ label: "Pedidos" });
  await sheetChoices.nth(1).selectOption({ label: "Notas Fiscais" });
  await click("#next");
  assert.match(
    await page.locator("#summary").innerText(),
    /Pedidos · 4 registros/,
  );
  await page
    .locator("#mapping .rule")
    .nth(1)
    .locator("select")
    .nth(0)
    .selectOption("text");
  await click("#field");
  await page
    .locator("#mapping .rule")
    .nth(2)
    .locator("select")
    .nth(0)
    .selectOption("decimal");
  await click("#field");
  await page
    .locator("#mapping .rule")
    .nth(3)
    .locator("select")
    .nth(0)
    .selectOption("decimal");
  await click("#confirm");
  await click("#compare");
  assert.equal(await page.locator("#list .matched").count(), 3);
  assert.equal(await page.locator("#list .divergent").count(), 1);
  await page.locator("#list .divergent button").click();
  assert.match(await page.locator("#evidence").innerText(), /B − A = 25/);
  await click("#cancel");
  await page.goto(origin);
  await fileInputs.nth(0).setInputFiles("data/examples/multi-large.xlsx");
  await fileInputs.nth(1).setInputFiles("data/examples/multi-b.xlsx");
  await sheetChoices.nth(0).selectOption({ label: "Pedidos" });
  await sheetChoices.nth(1).selectOption({ label: "Notas Fiscais" });
  await click("#next");
  assert.match(
    await page.locator("#summary").innerText(),
    /Pedidos · 990 registros/,
  );
  console.log(
    "XLSX OK — seleção de aba, filtros, aba oculta, valores numéricos e 990 registros.",
  );
  await page.goto(origin);
  const noNetwork = requests;
  const a = fileInputs.nth(0),
    b = fileInputs.nth(1);
  const feedback = page.locator(".feedback").nth(0);
  const sendCsv = (input, name, text, encoding = "utf8") =>
    input.setInputFiles({
      name,
      mimeType: "text/csv",
      buffer: Buffer.from(text, encoding),
    });
  await sendCsv(a, "a.csv", "Código,Preço\n001,125\n", "latin1");
  await feedback.getByText(/Windows-1252/).waitFor();
  await page.locator(".encoding").first().selectOption("windows-1252");
  assert.equal(await page.locator(".separator").first().inputValue(), ",");
  assert.match(await feedback.innerText(), /Código · Preço/);
  await sendCsv(b, "b.csv", "Ref\tPreço\n001\t125");
  await page.locator("#next:enabled").waitFor();
  assert.equal(await page.locator(".separator").nth(1).inputValue(), "tab");
  await click("#next");
  await click("#confirm");
  await click("#compare");
  assert.equal(await page.locator("#list .matched").count(), 1);
  assert.equal(requests, noNetwork);
  execFileSync("python", [
    "-c",
    `
from openpyxl import Workbook
from openpyxl.utils.datetime import CALENDAR_MAC_1904
from openpyxl.styles import Font
from datetime import date
for sheet in ("mac","win","iso","hidden"):
    w=Workbook()
    if sheet=="mac":w.epoch=CALENDAR_MAC_1904
    w.iso_dates=sheet=="iso"
    t=w.active
    t.merge_cells("A1:C1")
    t["A1"]="RELATÓRIO"
    t.append(["Pedido","Data","Preço"])
    t.append([1 if sheet=="mac" else "001",date(2026,12,22),0.000001])
    t["F2"].font=Font(bold=True)
    t["C4"]="=SUM(C3:C3)"
    if sheet=="hidden":t.row_dimensions[3].hidden=True
    w.save("data/examples/"+sheet+".xlsx")
from openpyxl.worksheet.table import Table, TableColumn
from openpyxl.worksheet.filters import AutoFilter, FilterColumn, Filters
for active in (True,False):
    w=Workbook()
    t=w.active
    t.append(["Pedido","Valor"])
    t.append(["001",10])
    tab=Table(displayName="Dados",ref="A1:B2")
    tab.tableColumns=[TableColumn(id=1,name="Pedido"),TableColumn(id=2,name="Valor")]
    tab.autoFilter=AutoFilter(ref=tab.ref)
    if active:tab.autoFilter.filterColumn.append(FilterColumn(colId=0,filters=Filters(filter=["001"])))
    t.add_table(tab)
    w.save("data/examples/table-"+str(active)+".xlsx")
`,
  ]);
  await page.goto(origin);
  await a.setInputFiles("data/examples/table-False.xlsx");
  await feedback.getByText(/1 registro · 2 colunas/).waitFor();
  await a.setInputFiles("data/examples/table-True.xlsx");
  await feedback.getByText(/filtros ativos da tabela/).waitFor();
  for (const right of ["win", "iso"]) {
    await page.goto(origin);
    const start = requests;
    await a.setInputFiles("data/examples/hidden.xlsx");
    await feedback.getByText(/mescladas/).waitFor();
    await page.locator(".header-row").first().fill("2");
    assert.match(await feedback.innerText(), /oculta/);
    for (const [i, name] of ["mac", right].entries()) {
      await fileInputs.nth(i).setInputFiles("data/examples/" + name + ".xlsx");
      await page
        .locator(".feedback")
        .nth(i)
        .getByText(/mescladas/)
        .waitFor();
      await page.locator(".header-row").nth(i).fill("2");
      assert.match(
        await page.locator(".feedback").nth(i).innerText(),
        /fórmulas em C4/,
      );
      await page.locator(".end-row").nth(i).fill("3");
    }
    await click("#next");
    assert.match(
      await page.locator("#summary").innerText(),
      /fora da conferência/,
    );
    await page.fill(".width", "3");
    await page
      .locator(".rule")
      .nth(1)
      .locator("select")
      .first()
      .selectOption("date");
    await click("#field");
    await page
      .locator(".rule")
      .nth(2)
      .locator("select")
      .first()
      .selectOption("decimal");
    await click("#confirm");
    await click("#compare");
    assert.equal(await page.locator("#list .matched").count(), 1);
    await click("#list button");
    assert.match(await page.locator("#evidence").innerText(), /2026-12-22/);
    await click("#cancel");
    const [download] = await Promise.all([
      page.waitForEvent("download"),
      click("#export"),
    ]);
    execFileSync("python", [
      "-c",
      `
import sys,openpyxl
with open(sys.argv[1],"rb") as f:
    t=openpyxl.load_workbook(f).active
    assert t.max_row==3
    assert t["B2"].value=="001" and t["H2"].value=="3"
    assert t["K2"].value=="1" and t["K3"].value=="001"
    assert t["L2"].value==t["L3"].value=="2026-12-22"
    assert "fora da conferência" in t["J2"].value
`,
      await download.path(),
    ]);
    assert.equal(requests, start);
  }
  console.log(
    "Dia 8 Chromium OK — CSV Windows-1252, cabeçalho mesclado, rodapé, data ISO, 1904 e chaves.",
  );

  assert.deepEqual(errors, []);
  await click("#logout button");
  await page.locator("#codigo").waitFor();
  assert.equal((await page.request.get(origin + "/app.mjs")).status(), 401);
  console.log("HTTPS OK — acesso privado e saída");
} finally {
  server?.close();
  rmSync(dir, { recursive: true, force: true });
  await browser.close();
}
