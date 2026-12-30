import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash, randomBytes } from "node:crypto";
import { pathToFileURL } from "node:url";
import worker from "./dist/worker.mjs";
const { chromium } = await import(pathToFileURL(process.argv[2]).href);
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 390, height: 840 } });
  page.setDefaultTimeout(6000);
  const errors = [];
  const code = randomBytes(32).toString("base64url"),
    origin = "https://confere.test";
  const env = {
    HOST: "confere.test",
    ACCESS_0: createHash("sha256").update(code).digest("hex"),
    ACCESS_1: "disabled",
    SESSION_KEY: randomBytes(32).toString("hex"),
  };
  const response = await worker.fetch(
    new Request(origin + "/entrar", {
      method: "POST",
      body: "codigo=" + code,
      headers: {
        Origin: origin,
        "Content-Type": "application/x-www-form-urlencoded",
        "Content-Length": "50",
      },
    }),
    env,
  );
  const cookie = response.headers.get("set-cookie").split(";")[0];
  page.on("pageerror", (e) => errors.push(e.message));
  let requests = 0;
  await page.route("**/*", async (route) => {
    const req = route.request();
    if (!req.url().startsWith(origin + "/") || req.method() !== "GET") {
      errors.push("Rede inesperada");
      return route.abort();
    }
    requests++;
    const res = await worker.fetch(
      new Request(req.url(), { headers: { cookie } }),
      env,
    );
    await route.fulfill({
      status: res.status,
      headers: Object.fromEntries(res.headers),
      body: await res.text(),
    });
  });
  const click = (selector) => page.locator(selector).click();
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
    await click("#save");
    await page.selectOption("#filter", "matched");
    assert.equal(await page.locator("#list tr").count(), 2);
    const download = page.waitForEvent("download");
    await click("#export");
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
} finally {
  await browser.close();
}
