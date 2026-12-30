import { readFileSync, writeFileSync, mkdirSync, copyFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
const web = fileURLToPath(new URL(".", import.meta.url));
const folder = process.argv[2] || join(web, "dist");
mkdirSync(folder, { recursive: true });
for (const name of [
  "index.html",
  "style.css",
  "app.mjs",
  "book.mjs",
  "core.mjs",
])
  copyFileSync(join(web, name), join(folder, name));
function example(dir, ...names) {
  const read = (name) =>
    readFileSync(join(web, "..", "examples", dir, name), "utf8");
  return {
    profile: JSON.parse(read("profile.json")),
    files: names.map((name) => [name, read(name)]),
  };
}
const examples = {
  orders: example("pedidos_notas", "pedidos.csv", "notas.csv"),
  stock: example("estoque", "contagem.csv", "sistema.csv"),
};
writeFileSync(
  join(folder, "examples.mjs"),
  "export default " + JSON.stringify(examples) + ";\n",
);
const assets = Object.fromEntries(
  [
    "index.html",
    "style.css",
    "app.mjs",
    "book.mjs",
    "core.mjs",
    "examples.mjs",
  ].map((name) => ["/" + name, readFileSync(join(folder, name), "utf8")]),
);
assets["/login.html"] = readFileSync(join(web, "login.html"), "utf8");
writeFileSync(
  join(folder, "worker.mjs"),
  "const assets=" +
    JSON.stringify(assets) +
    ";\n" +
    readFileSync(join(web, "worker.mjs"), "utf8"),
);
