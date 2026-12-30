import { check } from "./core.mjs";
const utf8 = new TextEncoder(),
  decode = new TextDecoder("utf-8", { fatal: true });
const crcTable = Uint32Array.from({ length: 256 }, (_, n) => {
  for (let i = 0; i < 8; i++) n = (n >>> 1) ^ (n & 1 ? 0xedb88320 : 0);
  return n;
});
function crc(data) {
  let n = -1;
  for (const c of data) n = (n >>> 8) ^ crcTable[(n ^ c) & 255];
  return (n ^ -1) >>> 0;
}
const bad = "XLSX inválido ou incompatível. Tente exportar como CSV.";
async function unpack(buffer) {
  const view = new DataView(buffer),
    bytes = new Uint8Array(buffer);
  const u32 = (p) => view.getUint32(p, true),
    u16 = (p) => view.getUint16(p, true);
  const end = bytes.length - 22;
  check(end >= 0 && u32(end) === 0x06054b50 && u16(end + 10) <= 128, bad);
  let p = u32(end + 16),
    total = 0;
  const parts = new Map();
  for (let j = 0; j < u16(end + 10); j++) {
    check(u32(p) === 0x02014b50 && !(u16(p + 8) & 1), bad);
    const method = u16(p + 10),
      size = u32(p + 24),
      compressed = u32(p + 20),
      start = u32(p + 42);
    const name = decode.decode(bytes.subarray(p + 46, p + 46 + u16(p + 28)));
    check(
      !parts.has(name) &&
        !name.includes("..") &&
        /^[\w.\-\/\[\]]+$/.test(name) &&
        !/(vba|externalLinks|embeddings|activeX|connections)/i.test(name),
      bad,
    );
    total += size;
    check(
      total <= 16 * 1024 * 1024 && size <= 8 * 1024 * 1024,
      "XLSX descompactado muito grande.",
    );
    check(
      [0, 8].includes(method) &&
        u32(start) === 0x04034b50 &&
        u16(start + 8) === method,
      bad,
    );
    const from = start + 30 + u16(start + 26) + u16(start + 28);
    check(from + compressed <= u32(end + 16), bad);
    let data = bytes.subarray(from, from + compressed);
    if (method === 8) {
      const reader = new Blob([data])
        .stream()
        .pipeThrough(new DecompressionStream("deflate-raw"))
        .getReader();
      let pos = 0;
      data = new Uint8Array(size);
      try {
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          check(pos + value.length <= size, bad);
          data.set(value, pos);
          pos += value.length;
        }
        check(pos === size, bad);
      } finally {
        await reader.cancel();
      }
    }
    check(data.length === size && crc(data) === u32(p + 16), bad);
    parts.set(name, data);
    p += 46 + u16(p + 28) + u16(p + 30) + u16(p + 32);
  }
  return parts;
}
const all = (e, name) => Array.from(e.getElementsByTagNameNS("*", name));
function xml(bytes) {
  check(bytes, bad);
  const text = decode.decode(bytes);
  check(!/<!DOCTYPE|<!ENTITY|<\?xml-stylesheet|\x00/i.test(text), bad);
  const doc = new DOMParser().parseFromString(text, "application/xml");
  check(!all(doc, "parsererror").length, bad);
  return doc;
}
function string(e) {
  check(e && !all(e, "rPh").length, bad);
  const value = all(e, "t")
    .map((t) => t.textContent)
    .join("");
  check(value.length <= 2048 && !/_x[\da-f]{4}_/i.test(value), bad);
  return value;
}
const on = (x) => x === "1" || x === "true";
export async function xlsx(buffer) {
  const files = await unpack(buffer);
  const workbook = xml(files.get("xl/workbook.xml"));
  check(
    !all(workbook, "workbookPr").some((p) => on(p.getAttribute("date1904"))),
    bad,
  );
  const rels = xml(files.get("xl/_rels/workbook.xml.rels"));
  const links = all(rels, "Relationship");
  const sheets = all(workbook, "sheet")
    .filter(
      (s) => !s.hasAttribute("state") || s.getAttribute("state") === "visible",
    )
    .map((s) => {
      const id = s.getAttributeNS(
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
        "id",
      );
      const found = links.filter((r) => r.getAttribute("Id") === id);
      check(id && found.length === 1, bad);
      const r = found[0];
      const target = r.getAttribute("Target") || "";
      if (
        r.getAttribute("Type") !==
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
      )
        return null;
      const path = target.startsWith("/") ? target.slice(1) : "xl/" + target;
      check(
        !r.hasAttribute("TargetMode") &&
          /^xl\/worksheets\/[\w.-]+\.xml$/.test(path) &&
          files.has(path),
        bad,
      );
      return { name: s.getAttribute("name"), path };
    })
    .filter(Boolean);
  check(
    sheets.length > 0 &&
      sheets.length <= 64 &&
      sheets.every((s) => s.name) &&
      new Set(sheets.map((s) => s.name)).size === sheets.length,
    "Nenhuma aba de dados visível ou nomes de abas inválidos.",
  );
  return {
    sheets: sheets.map((s) => s.name),
    read(index) {
      check(
        Number.isInteger(index) && sheets[index],
        "Selecione uma aba de dados.",
      );
      return readSheet(files, sheets[index].path);
    },
  };
}
function readSheet(files, path) {
  const sheet = xml(files.get(path));
  check(sheet.documentElement.localName === "worksheet", bad);
  check(
    !["f", "mergeCell", "filterColumn", "hyperlink"].some(
      (k) => all(sheet, k).length,
    ) &&
      !all(sheet, "sheetPr").some((p) => on(p.getAttribute("filterMode"))) &&
      !all(sheet, "col").some((c) => on(c.getAttribute("hidden"))),
    "Na aba escolhida, remova fórmulas, células mescladas, filtros ativos, links e colunas ocultas.",
  );
  const shared = files.has("xl/sharedStrings.xml")
    ? all(xml(files.get("xl/sharedStrings.xml")), "si").map(string)
    : [];
  const rows = [];
  let count = 0,
    chars = 0;
  for (const row of all(sheet, "row")) {
    const n = Number(row.getAttribute("r"));
    check(
      n > rows.length &&
        Number.isInteger(n) &&
        n <= 10100 &&
        !on(row.getAttribute("hidden")),
      "Confira os números e a visibilidade das linhas.",
    );
    const values = [];
    for (const cell of all(row, "c")) {
      const ref = /^([A-Z]{1,2})(\d+)$/.exec(cell.getAttribute("r"));
      check(ref && Number(ref[2]) === n, bad);
      const col = [...ref[1]].reduce(
        (v, c) => 26 * v + c.charCodeAt(0) - 64,
        0,
      );
      check(col > values.length && col <= 64 && ++count <= 100000, bad);
      const kind = cell.getAttribute("t") || "n",
        raw = all(cell, "v")[0]?.textContent ?? "";
      let value = "";
      if (kind === "inlineStr") value = string(all(cell, "is")[0]);
      else if (kind === "s") {
        check(/^\d+$/.test(raw) && shared[Number(raw)] !== undefined, bad);
        value = shared[Number(raw)];
      } else if (kind === "n") {
        check(!raw || /^-?\d{1,24}(\.\d{1,15})?$/.test(raw), bad);
        if (raw) value = { number: raw };
      } else
        throw Error("Converta células de erro ou tipos especiais em texto.");
      chars += typeof value === "string" ? value.length : raw.length;
      check(chars <= 4000000, bad);
      values[col - 1] = value;
    }
    rows[n - 1] = values;
  }
  return rows;
}
// ZIP sem compressão. Todos os valores do relatório são texto explícito.
function archive(files) {
  const little = (n, size = 4) =>
    Array.from({ length: size }, (_, i) => (n >>> (8 * i)) & 255);
  const short = (n) => little(n, 2);
  let offset = 0,
    length = 0;
  const blocks = [],
    central = [];
  for (const [name, source] of Object.entries(files)) {
    const data = utf8.encode(source),
      path = utf8.encode(name);
    const meta = [
      20,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      33,
      0,
      ...little(crc(data)),
      ...little(data.length),
      ...little(data.length),
      ...short(path.length),
      0,
      0,
    ];
    const head = new Uint8Array([80, 75, 3, 4, ...meta, ...path]);
    const entry = new Uint8Array([
      80,
      75,
      1,
      2,
      20,
      0,
      ...meta,
      ...Array(10).fill(0),
      ...little(offset),
      ...path,
    ]);
    blocks.push(head, data);
    central.push(entry);
    offset += head.length + data.length;
    length += entry.length;
  }
  const count = short(central.length);
  return new Blob(
    [
      ...blocks,
      ...central,
      new Uint8Array([
        80,
        75,
        5,
        6,
        0,
        0,
        0,
        0,
        ...count,
        ...count,
        ...little(length),
        ...little(offset),
        0,
        0,
      ]),
    ],
    {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    },
  );
}
function escape(x) {
  return String(x)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replace(/_x([\da-f]{4})_/gi, "_x005F_x$1_");
}
export function report(rows) {
  const pkg = "http://schemas.openxmlformats.org/package/2006/",
    office =
      "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main";
  const rel = (type, path) =>
    '<Relationships xmlns="' +
    pkg +
    'relationships"><Relationship Id="rId1" Type="' +
    office +
    "/" +
    type +
    '" Target="' +
    path +
    '"/></Relationships>';
  const parts = [];
  let size = 0;
  for (const row of rows) {
    const cells = row
      .map(
        (x) =>
          '<c t="inlineStr"><is><t xml:space="preserve">' +
          escape(x) +
          "</t></is></c>",
      )
      .join("");
    size += cells.length;
    check(
      size < 24000000,
      "Relatório muito grande. Divida os arquivos em lotes.",
    );
    parts.push("<row>" + cells + "</row>");
  }
  return archive({
    "[Content_Types].xml":
      '<Types xmlns="' +
      pkg +
      'content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
    "_rels/.rels": rel("officeDocument", "xl/workbook.xml"),
    "xl/workbook.xml":
      '<workbook xmlns="' +
      ns +
      '" xmlns:r="' +
      office +
      '"><sheets><sheet name="Conferência" sheetId="1" r:id="rId1"/></sheets></workbook>',
    "xl/_rels/workbook.xml.rels": rel("worksheet", "worksheets/sheet1.xml"),
    "xl/worksheets/sheet1.xml":
      '<worksheet xmlns="' +
      ns +
      '"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="32" width="22" customWidth="1"/></cols><sheetData>' +
      parts.join("") +
      "</sheetData></worksheet>",
  });
}
