import assert from "node:assert/strict";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { createHash, randomBytes } from "node:crypto";
import { compare, csv, table } from "./core.mjs";
import { report } from "./book.mjs";
import examples from "./dist/examples.mjs";
import worker from "./dist/worker.mjs";
for (const [name, { files, profile }] of Object.entries(examples)) {
  const expected = JSON.parse(
    readFileSync(
      "examples/" +
        (name === "orders" ? "pedidos_notas" : "estoque") +
        "/expected.json",
    ),
  );
  const tables = files.map(([, data]) => table(csv(data, ";"), 1));
  const rules = [...profile.keys, ...profile.comparisons].map((r) => ({
    type: r.kind ?? "key",
    cols: [r.left.index - 1, r.right.index - 1],
    tol: r.absolute_tolerance?.replace(".", ","),
  }));
  const groups = compare(tables, rules);
  assert.equal(groups.length, expected.groups.length);
  for (const item of expected.groups) {
    const g = groups.find(
      (g) => JSON.stringify(g.key) === JSON.stringify(item.key),
    );
    assert.equal(g.status, item.status);
    assert.deepEqual(
      g.rows.map((s) => s.map((r) => r.n)),
      [item.left_rows, item.right_rows],
    );
    if (item.difference != null)
      assert.equal(
        Number(g.details[0].diff.replace(",", ".")),
        Number(item.difference),
      );
    if (item.difference_days != null)
      assert.equal(g.details[1].diff, item.difference_days + " dia(s)");
  }
}
assert.deepEqual(csv('a;"b;c"\r\n"1""x";"d\ne"\n', ";"), [
  ["a", "b;c"],
  ['1"x', "d\ne"],
]);
assert.throws(() => csv('"x', ";"));
assert.throws(() => table(csv("a;a\n1;2", ";"), 1));
function test(a, b, type = "decimal", tol = "0,01", key = "01") {
  return compare(
    [a, b].map((x) =>
      table(
        [
          ["chave", "valor"],
          [key, x],
        ],
        1,
      ),
    ),
    [
      { type: "key", cols: [0, 0] },
      { type, cols: [1, 1], tol },
    ],
  )[0].status;
}
assert.equal(test("9007199254740993,05", "9007199254740993,06"), "matched");
assert.equal(test("-0,01", "0,01"), "divergent");
assert.equal(test("1.234,50", { number: "1234.5" }), "matched");
assert.equal(test("1.2", "1.2"), "invalid");
assert.equal(test("31/02/2026", "03/03/2026", "date"), "invalid");
assert.equal(test("01/01/1970", { number: "25569" }, "date"), "matched");
assert.equal(test("a", "a", "text", "0", { number: "1" }), "invalid");
assert.equal(test("a", "A", "text"), "divergent");
mkdirSync("data", { recursive: true });
writeFileSync(
  "data/web.xlsx",
  new Uint8Array(
    await report([
      ["Chave", "Valor"],
      ["001", "=1+1"],
      ["x", "<ab>&"],
    ]).arrayBuffer(),
  ),
);
console.log(
  "Web OK — gabaritos, referências, decimais, datas, CSV e exportação.",
);
const secret = () => randomBytes(32).toString("base64url");
const hash = (x) => createHash("sha256").update(x).digest("hex");
const codes = [secret(), secret()];
const env = {
  HOST: "confere.test",
  SESSION_KEY: secret(),
  ACCESS_0: hash(codes[0]),
  ACCESS_1: hash(codes[1]),
};
const origin = "https://" + env.HOST;
const fetchApp = (path, cookie = "") =>
  worker.fetch(new Request(origin + path, { headers: { cookie } }), env);
function post(code, from = origin, path = "/entrar") {
  const body = "codigo=" + code;
  return worker.fetch(
    new Request(origin + path, {
      method: "POST",
      headers: {
        Origin: from,
        "Content-Length": String(body.length),
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body,
    }),
    env,
  );
}
assert.equal((await post(codes[0], "https://other.test")).status, 403);
const denied = await post(secret());
assert.equal(denied.headers.get("set-cookie"), null);
assert.match(await denied.text(), /Código inválido/);
assert.equal((await fetchApp("/app.mjs")).status, 401);
assert.match(await (await fetchApp("/")).text(), /Código de acesso/);
for (const [i, code] of codes.entries()) {
  const response = await post(code);
  assert.equal(response.status, 303);
  const header = response.headers.get("set-cookie");
  assert.match(
    header,
    /HttpOnly; Secure; SameSite=Strict; Path=\/; Max-Age=3600/,
  );
  const cookie = header.split(";")[0];
  assert.match(await (await fetchApp("/", cookie)).text(), /Quais planilhas/);
  assert.equal((await fetchApp("/app.mjs", cookie + "x")).status, 401);
  assert.equal((await fetchApp("/app.mjs", cookie)).status, 200);
  env["ACCESS_" + i] = hash(secret());
  assert.equal((await fetchApp("/app.mjs", cookie)).status, 401);
}
assert.match(
  (await post("", origin, "/sair")).headers.get("set-cookie"),
  /Max-Age=0/,
);
console.log(
  "Worker OK — acesso anônimo, origem, duas chaves, cookie, revogação e saída.",
);
