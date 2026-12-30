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
        if (excel) await page.locator("input[type=number]").nth(i).fill("3");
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
  assert.match(await page.locator("#error").innerText(), /fórmulas/);
  await sheetChoices.nth(0).selectOption({ label: "Filtro ativo" });
  assert.equal(await page.locator("#next").isEnabled(), false);
  assert.match(await page.locator("#error").innerText(), /filtros ativos/);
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
  await click("#logout button");
  await page.locator("#codigo").waitFor();
  assert.equal((await page.request.get(origin + "/app.mjs")).status(), 401);
  console.log("HTTPS OK — acesso privado e saída");
} finally {
  server?.close();
  rmSync(dir, { recursive: true, force: true });
  await browser.close();
}
