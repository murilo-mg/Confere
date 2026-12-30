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
export function separator(text) {
  const counts = new Map([
    [";", 0],
    [",", 0],
    ["\t", 0],
  ]);
  let inside = false;
  for (const c of text) {
    if (c === '"') inside = !inside;
    if (inside) continue;
    if (c === "\n" || c === "\r") break;
    if (counts.has(c)) counts.set(c, counts.get(c) + 1);
  }
  return [...counts].sort((a, b) => b[1] - a[1])[0][0];
}
export function table(rows, header, xlsx = false, end = rows.length) {
  check(
    Number.isInteger(header) && header >= 1 && header <= 100,
    "Indique um cabeçalho de 1 a 100.",
  );
  check(
    Number.isInteger(end) && end > header && end <= rows.length,
    "A última linha deve estar depois do cabeçalho e dentro das " +
      rows.length +
      " linhas do arquivo.",
  );
  const blocked = rows.blocks?.find((b) => b.first <= end && b.last >= header);
  if (blocked)
    throw Error(
      blocked.why +
        ". Ajuste o intervalo ou use uma cópia com valores visíveis e sem mesclagens.",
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
  rows.slice(header, end).forEach((r, i) => {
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
  return { names, records, header, end, total: rows.length };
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
    if (!/^\d{1,7}$/.test(x.number)) return null;
    const n = Number(x.number);
    if (x.date1904) return n <= 2957003 ? n - 24107 : null;
    if (n === 0 || n === 60 || n > 2958465) return null;
    return n - (n < 60 ? 25568 : 25569);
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
export function display(x, type) {
  if (type === "date" && typeof x === "object") {
    const days = date(x);
    if (days !== null)
      return new Date(days * 86400000).toISOString().slice(0, 10);
  }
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
  for (const r of keys) {
    if (r.width != null)
      check(
        Number.isInteger(r.width) && r.width >= 1 && r.width <= 15,
        "Indique de 1 a 15 dígitos para a chave numérica.",
      );
  }
  let groups = new Map();
  tables.forEach((t, s) =>
    t.records.forEach((row) => {
      const key = keys.map((r) => {
        const value = row.values[r.cols[s]];
        if (r.width == null || typeof value === "string") return value;
        if (!/^\d{1,15}$/.test(value.number) || value.number.length > r.width)
          return value;
        return value.number.padStart(r.width, "0");
      });
      const bad = key.some(
        (x) => typeof x !== "string" || !x.trim() || x.length > 180,
      );
      const id = bad ? s + "-" + row.n : JSON.stringify(key);
      if (!groups.has(id))
        groups.set(id, {
          key: key.map((x) => display(x)),
          bad,
          rows: [[], []],
        });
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
