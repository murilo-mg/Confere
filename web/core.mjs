export const statuses = {
  matched: "Confere",
  divergent: "Divergente",
  only_left: "Só em A",
  only_right: "Só em B",
  duplicate: "Duplicado",
  invalid: "Inválido",
};
export const types = {
  decimal: "Número (1.234,56)",
  date: "Data",
  text: "Texto exato",
};
export function check(ok, message) {
  if (!ok) throw Error(message);
}
export function csv(text, sep) {
  check(
    !/[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(text),
    "CSV com caracteres inválidos.",
  );
  const rows = [];
  let row = [],
    value = "",
    quoted = false,
    closed = false,
    count = 0;
  for (let i = 0; i <= text.length; i++) {
    let c = text[i];
    if (quoted) {
      check(c !== undefined, "Aspas abertas no fim do CSV.");
      if (c !== '"') value += c;
      else if (text[i + 1] === '"') {
        value += '"';
        i++;
      } else {
        quoted = false;
        closed = true;
      }
    } else if (c === sep || c === "\n" || c === "\r" || c === undefined) {
      if (c === undefined && !value && !row.length && !closed) break;
      row.push(value);
      value = "";
      closed = false;
      check(
        ++count <= 100000 && row.length <= 64 && rows.length < 10100,
        "Limite de linhas, células ou colunas excedido.",
      );
      if (c !== sep) {
        rows.push(row);
        row = [];
        if (c === "\r" && text[i + 1] === "\n") i++;
      }
    } else {
      check(!closed, "Texto após o fechamento de aspas.");
      if (c === '"') {
        check(!value, "Aspas em posição inválida.");
        quoted = true;
      } else value += c;
    }
    check(value.length <= 2048, "Uma célula ultrapassa 2.048 caracteres.");
  }
  return rows;
}
export function table(rows, header, xlsx = false) {
  check(
    Number.isInteger(header) && header >= 1 && header <= 100,
    "Indique um cabeçalho de 1 a 100.",
  );
  const names = Array.from(rows[header - 1] || [], (x) =>
    typeof x === "string" ? x.trim() : "",
  );
  check(
    names.length >= 2 &&
      names.every((x) => x && x.length <= 100) &&
      new Set(names).size === names.length,
    "Confira o cabeçalho e o separador. Use pelo menos dois títulos distintos e sem espaços vazios.",
  );
  const records = [];
  rows.slice(header).forEach((r, i) => {
    const n = i + header + 1;
    if (!r.some((v) => v !== "" && v != null)) return;
    check(
      xlsx ? r.length <= names.length : r.length === names.length,
      "Confira o número de colunas no registro " + n + ".",
    );
    records.push({ n, values: names.map((_, k) => r[k] ?? "") });
  });
  check(
    records.length && records.length <= 10000,
    "Use de 1 a 10 mil registros.",
  );
  return { names, records };
}
// Seis casas fixas. Células numéricas XLSX usam ponto e nunca passam por parseFloat.
function decimal(x) {
  if (typeof x === "object") x = x.number;
  else {
    if (!/^[+-]?(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d{1,6})?$/.test(x)) return null;
    x = x.replaceAll(".", "").replace(",", ".");
  }
  if (!/^[+-]?\d{1,24}(\.\d{1,6})?$/.test(x)) return null;
  const [whole, fraction = ""] = x.split(".");
  return BigInt(whole + fraction.padEnd(6, "0"));
}
function format(n) {
  const digits = (n < 0n ? -n : n).toString().padStart(7, "0");
  const dec = digits.slice(-6).replace(/0+$/, "");
  return (n < 0n ? "−" : "") + digits.slice(0, -6) + (dec ? "," + dec : "");
}
function date(x) {
  if (typeof x === "object") {
    const n = Number(x.number);
    return Number.isInteger(n) && n > 60 && n <= 2958465 ? n - 25569 : null;
  }
  const iso = /^\d{2}\/\d{2}\/\d{4}$/.test(x)
    ? x.split("/").reverse().join("-")
    : x;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return null;
  const d = Date.parse(iso + "T00:00:00Z");
  return Number.isFinite(d) && new Date(d).toISOString().slice(0, 10) === iso
    ? d / 86400000
    : null;
}
export function display(x) {
  return typeof x === "object" ? x.number.replace(".", ",") : x;
}
export function compare(tables, rules) {
  const keys = rules.filter((r) => r.type === "key"),
    fields = rules.filter((r) => r.type !== "key");
  check(
    keys.length && fields.length,
    "Inclua uma chave e ao menos uma comparação.",
  );
  for (const [s, t] of tables.entries()) {
    const cols = rules.map((r) => r.cols[s]);
    check(
      cols.every((i) => t.names[i]) && new Set(cols).size === cols.length,
      "Cada coluna só pode ser usada uma vez por arquivo.",
    );
  }
  const tolerances = fields.map((r) => {
    if (r.type !== "decimal") return 0n;
    const v = decimal(r.tol);
    check(
      v !== null && v >= 0n,
      "Informe uma tolerância positiva ou zero com vírgula decimal.",
    );
    return v;
  });
  let groups = new Map();
  tables.forEach((t, s) =>
    t.records.forEach((row) => {
      const key = keys.map((r) => row.values[r.cols[s]]);
      const bad = key.some(
        (x) => typeof x !== "string" || !x.trim() || x.length > 180,
      );
      const id = bad ? s + "-" + row.n : JSON.stringify(key);
      if (!groups.has(id))
        groups.set(id, { key: key.map(display), bad, rows: [[], []] });
      groups.get(id).rows[s].push(row);
    }),
  );
  const results = Array.from(groups.values());
  for (const g of results) {
    const [a, b] = g.rows;
    g.decision = "Pendente";
    g.note = "";
    g.details = [];
    if (g.bad) g.status = "invalid";
    else if (a.length > 1 || b.length > 1) g.status = "duplicate";
    else if (!a.length || !b.length)
      g.status = a.length ? "only_left" : "only_right";
    else {
      g.status = "matched";
      fields.forEach(({ cols, type }, i) => {
        const parse = {
          decimal,
          date,
          text: (x) => (typeof x === "string" && x.trim() ? x : null),
        }[type];
        const [x, y] = g.rows.map((side, s) => parse(side[0].values[cols[s]]));
        const invalid = x === null || y === null;
        let diff = "Inválido",
          equal = false;
        if (!invalid) {
          if (type === "text") {
            equal = x === y;
            diff = equal ? "Igual" : "Diferente";
          } else if (type === "date") {
            equal = x === y;
            diff = y - x + " dia(s)";
          } else {
            equal = (y > x ? y - x : x - y) <= tolerances[i];
            diff = format(y - x);
          }
        }
        if (invalid) g.status = "invalid";
        else if (!equal && g.status !== "invalid") g.status = "divergent";
        g.details.push({ diff, equal });
      });
    }
  }
  return results;
}
