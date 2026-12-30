import {
  compare,
  separator,
  csv,
  table,
  display,
  check,
  statuses,
  types,
} from "./core.mjs";
import { xlsx, report } from "./book.mjs";
import examples from "./examples.mjs";
const $ = (id) => document.getElementById(id);
const el = (tag, text) => {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  return e;
};
const option = (s, text, value) => s.add(new Option(text, value));
const decisions = ["Pendente", "Revisado", "Investigar", "Solicitar correção"];
const sources = [];
let tables = [],
  rules = [],
  groups = [],
  page = 0,
  selected;
function message(text = "") {
  $("error").hidden = !text;
  $("error").textContent = text;
  if (text) $("error").scrollIntoView({ block: "center" });
}
function guarded(fn) {
  try {
    message();
    fn();
  } catch (e) {
    message(e.message);
  }
}
function step(n) {
  message();
  ["files", "rules", "review"].forEach((k, i) => {
    $(k).hidden = n !== i;
    const span = document.querySelectorAll("nav span")[i];
    if (n === i) {
      span.setAttribute("aria-current", "step");
      $(k).querySelector("h1").focus();
    } else span.removeAttribute("aria-current");
  });
}
$("help").onclick = () => $("guide").showModal();
$("logout").hidden = !document.querySelector('meta[name="session"]');
function ready() {
  $("next").disabled = !sources.every(
    (s) => s.file && s.prepared && !s.loading,
  );
}
const countRows = (t) =>
  t.records.length + (t.records.length === 1 ? " registro" : " registros");
function describe(s, t) {
  const ignored = t.total - t.end;
  const note =
    ignored === 0
      ? ""
      : ignored === 1
        ? " · 1 linha final fora da conferência"
        : " · " + ignored + " linhas finais fora da conferência";
  const lines =
    t.end === t.header + 1
      ? "Linha " + t.end
      : "Linhas " + (t.header + 1) + " a " + t.end;
  return (
    "Cabeçalho na linha " +
    t.header +
    " · " +
    lines +
    note +
    (s.excel ? "" : " · " + s.encoding.selectedOptions[0].text)
  );
}
for (const side of ["A", "B"]) {
  const card = $("file").content.firstElementChild.cloneNode(true);
  $("sources").append(card);
  card.querySelector("strong").textContent = "Arquivo " + side;
  const input = card.querySelector("input[type=file]"),
    header = card.querySelector(".header-row"),
    sep = card.querySelector(".separator"),
    sheet = card.querySelector(".sheet"),
    drop = card.querySelector(".drop");
  const end = card.querySelector(".end-row"),
    encoding = card.querySelector(".encoding"),
    feedback = card.querySelector(".feedback");
  const s = { header, sep, sheet, card, end, encoding };
  function refresh() {
    s.prepared = null;
    feedback.classList.remove("issue");
    feedback.textContent = s.sheetIssue || "";
    if (s.sheetIssue) feedback.classList.add("issue");
    try {
      if (s.data != null) {
        check(!end.validity.badInput, "Confira a última linha.");
        const rows = s.excel
          ? s.data
          : csv(s.data, sep.value === "tab" ? "\t" : sep.value);
        const t = table(
          rows,
          Number(header.value),
          s.excel,
          end.value === "" ? rows.length : Number(end.value),
        );
        s.prepared = t;
        feedback.textContent =
          countRows(t) +
          " · " +
          t.names.length +
          " colunas\n" +
          describe(s, t) +
          "\n" +
          t.names.slice(0, 5).join(" · ") +
          (t.names.length > 5 ? " …" : "");
      }
    } catch (e) {
      feedback.classList.add("issue");
      feedback.textContent = e.message;
    }
    ready();
  }
  function decodeCSV() {
    s.data = null;
    try {
      s.data = new TextDecoder(encoding.value, { fatal: true }).decode(
        s.buffer,
      );
      const delim = separator(s.data);
      sep.value = delim === "\t" ? "tab" : delim;
      refresh();
    } catch {
      refresh();
      feedback.classList.add("issue");
      feedback.textContent =
        "Codificação inválida. Se o CSV veio do Excel, experimente Windows-1252.";
    }
  }
  encoding.onchange = decodeCSV;
  header.oninput = end.oninput = sep.onchange = refresh;
  sources.push(s);
  input.setAttribute("aria-label", "Arquivo " + side);
  s.pick = async (file) => {
    message();
    s.sheetIssue = "";
    s.file = null;
    s.prepared = null;
    s.buffer = null;
    end.value = "";
    feedback.textContent = "";
    encoding.value = "utf-8";
    s.data = null;
    s.book = null;
    s.sheetName = "";
    sheet.replaceChildren();
    sheet.parentElement.hidden = true;
    s.loading = true;
    ready();
    s.task = Symbol();
    const task = s.task;
    card.querySelector(".actions").hidden = true;
    const label = card.querySelector("b"),
      hint = card.querySelector("small");
    label.textContent = "Lendo…";
    hint.textContent = "";
    try {
      check(
        file &&
          /\.(xlsx|csv)$/i.test(file.name) &&
          file.size > 0 &&
          file.size <= 4194304,
        "Escolha um CSV ou XLSX de até 4 MB.",
      );
      const buffer = await file.arrayBuffer(),
        excel = /\.xlsx$/i.test(file.name);
      const parsed = excel ? await xlsx(buffer) : null;
      if (task !== s.task) return;
      Object.assign(s, {
        data: null,
        book: excel ? parsed : null,
        excel,
        file,
        buffer,
      });
      label.textContent = file.name;
      hint.textContent = "Clique para trocar";
      card.querySelector(".actions").hidden = false;
      encoding.parentElement.hidden = sep.parentElement.hidden = excel;
      header.value = 1;
      if (excel) {
        sheet.parentElement.hidden = false;
        option(sheet, "Selecione uma aba", "");
        parsed.sheets.forEach((name, index) =>
          option(sheet, name, String(index)),
        );
        if (parsed.sheets.length === 1) {
          sheet.value = "0";
          sheet.onchange();
        } else hint.textContent = "Escolha a aba de dados abaixo";
      }
      if (!excel) decodeCSV();
    } catch (e) {
      if (task !== s.task) return;
      label.textContent = "Escolher arquivo";
      hint.textContent = "ou arraste para cá";
      message(
        "Arquivo " +
          side +
          " · " +
          (e.name === "Error"
            ? e.message
            : "Confira o formato. Use CSV UTF-8 ou XLSX simples."),
      );
    } finally {
      if (task === s.task) {
        s.loading = false;
        ready();
      }
    }
  };
  sheet.onchange = () => {
    message();
    s.sheetIssue = "";
    s.data = null;
    s.sheetName = "";
    end.value = "";
    card.querySelector("small").textContent = "Escolha a aba de dados abaixo";
    if (sheet.value !== "") {
      try {
        s.data = s.book.read(Number(sheet.value));
        s.sheetName = sheet.options[sheet.selectedIndex].text;
        header.value = 1;
        card.querySelector("small").textContent = "Clique para trocar";
      } catch (e) {
        s.sheetIssue = e.message;
      }
    }
    refresh();
  };
  input.onchange = () => {
    if (input.files[0]) s.pick(input.files[0]);
    input.value = "";
  };
  drop.ondragover = (e) => {
    e.preventDefault();
    drop.classList.add("over");
  };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => {
    e.preventDefault();
    drop.classList.remove("over");
    s.pick(e.dataTransfer.files.length === 1 ? e.dataTransfer.files[0] : null);
  };
}
function invalidate() {
  $("confirm").checked = false;
  $("compare").disabled = true;
}
function add(type, cols, tol = "0", required = false) {
  const row = el("div");
  row.className = "rule";
  const control = (title, node) => {
    const label = el("label", title);
    label.append(node);
    row.append(label);
    return node;
  };
  const kind = control("Regra", el("select"));
  for (const [value, name] of Object.entries(
    type === "key" ? { key: "Chave" } : types,
  ))
    option(kind, name, value);
  kind.value = type;
  tables.forEach((t, i) => {
    const sel = control("Arquivo " + "AB"[i], el("select"));
    t.names.forEach((name, j) => option(sel, name, j));
    sel.selectedIndex = cols[i];
  });
  const threshold = control("Tolerância", el("input"));
  threshold.value = tol;
  if (type === "key") {
    const width = control("Dígitos (opcional)", el("input"));
    width.className = "width";
    width.inputMode = "numeric";
    width.maxLength = 2;
    width.placeholder = "Só texto";
  }
  threshold.maxLength = 30;
  kind.onchange = () =>
    (threshold.parentElement.hidden = kind.value !== "decimal");
  kind.onchange();
  if (!required) {
    const del = el("button", "Remover");
    del.onclick = () => {
      row.remove();
      invalidate();
    };
    row.append(del);
  }
  row.oninput = invalidate;
  $("mapping").append(row);
  invalidate();
}
function read() {
  return [...$("mapping").children].map((row) => {
    const [type, a, b] = row.querySelectorAll("select");
    const width = row.querySelector(".width")?.value;
    check(
      !width || /^(?:[1-9]|1[0-5])$/.test(width),
      "A largura da chave deve ser de 1 a 15 dígitos.",
    );
    return {
      type: type.value,
      width: width ? Number(width) : null,
      cols: [a.selectedIndex, b.selectedIndex],
      tol: row.querySelector("input").value,
    };
  });
}
function prepare(profile) {
  tables = sources.map((s) => {
    check(s.prepared && !s.loading, "Confira os arquivos e os intervalos.");
    return s.prepared;
  });
  $("summary").replaceChildren(
    ...tables.map((t, i) =>
      el(
        "article",
        "AB"[i] +
          " · " +
          sources[i].file.name +
          (sources[i].sheetName ? " / " + sources[i].sheetName : "") +
          " · " +
          countRows(t) +
          "\n" +
          describe(sources[i], t),
      ),
    ),
  );
  const [a, b] = sources.map((s) => new Uint8Array(s.buffer));
  $("repeat").hidden =
    sources[0].sheetName !== sources[1].sheetName ||
    a.length !== b.length ||
    !a.every((v, i) => b[i] === v);
  $("mapping").replaceChildren();
  if (profile) {
    for (const r of profile.keys)
      add("key", [r.left.index - 1, r.right.index - 1], "0", true);
    for (const r of profile.comparisons)
      add(
        r.kind,
        [r.left.index - 1, r.right.index - 1],
        (r.absolute_tolerance || "0").replace(".", ","),
        true,
      );
  } else {
    add("key", [0, 0], "0", true);
    add("decimal", [1, 1], "0", true);
  }
  step(1);
}
$("next").onclick = () => guarded(() => prepare());
for (const id of ["orders", "stock"]) {
  $(id).onclick = async () => {
    const example = examples[id];
    const picks = example.files.map(([name, data], i) =>
      sources[i].pick(new File([data], name)),
    );
    const tasks = sources.map((s) => s.task);
    await Promise.all(picks);
    if (sources.every((s, i) => s.prepared && s.task === tasks[i]))
      guarded(() => prepare(example.profile));
  };
}
$("back").onclick = () => step(0);
for (const id of ["key", "field"])
  $(id).onclick = () =>
    guarded(() => {
      const current = read();
      check(current.length < 8, "Use até oito regras.");
      const cols = tables.map((t, s) =>
        t.names.findIndex((_, i) => !current.some((r) => r.cols[s] === i)),
      );
      check(
        !cols.includes(-1),
        "Todas as colunas de um arquivo já estão em uso.",
      );
      add(id === "key" ? "key" : "text", cols);
    });
$("confirm").onchange = () => ($("compare").disabled = !$("confirm").checked);
$("compare").onclick = () =>
  guarded(() => {
    rules = read();
    groups = compare(tables, rules);
    $("filter").replaceChildren();
    option($("filter"), "Todos (" + groups.length + ")", "");
    for (const [k, v] of Object.entries(statuses))
      option(
        $("filter"),
        v + " (" + groups.filter((g) => g.status === k).length + ")",
        k,
      );
    page = 0;
    render();
    step(2);
  });
option($("decisionFilter"), "Todas", "");
for (const d of decisions) {
  option($("decision"), d, d);
  option($("decisionFilter"), d, d);
}
const keyText = (g) => g.key.join(" / ") || "Sem chave";
function render() {
  const pending = groups.filter((g) => g.decision === "Pendente").length,
    matched = groups.filter((g) => g.status === "matched").length;
  $("stats").textContent =
    groups.length +
    " grupos · " +
    matched +
    " conferem · " +
    (groups.length - matched) +
    " com exceções · " +
    pending +
    " sem revisão";
  const shown = groups.filter(
    (g) =>
      (!$("filter").value || g.status === $("filter").value) &&
      (!$("decisionFilter").value ||
        g.decision === $("decisionFilter").value) &&
      keyText(g).toLowerCase().includes($("search").value.toLowerCase()),
  );
  const pages = Math.max(1, Math.ceil(shown.length / 30));
  page = Math.min(page, pages - 1);
  $("page").textContent =
    shown.length + " grupos · Página " + (page + 1) + " de " + pages;
  $("prev").disabled = !page;
  $("more").disabled = page + 1 === pages;
  $("list").replaceChildren(
    ...shown.slice(page * 30, page * 30 + 30).map((g) => {
      const row = el("tr");
      row.className = g.status;
      for (const text of [
        keyText(g),
        statuses[g.status],
        g.rows.map((set) => set.length).join(" / "),
        g.decision,
      ])
        row.append(el("td", text));
      const td = el("td"),
        button = el("button", "Abrir");
      button.onclick = () => openGroup(g);
      td.append(button);
      row.append(td);
      return row;
    }),
  );
}
for (const id of ["filter", "decisionFilter", "search"])
  $(id).oninput = () => {
    page = 0;
    render();
  };
$("prev").onclick = () => {
  page--;
  render();
};
$("more").onclick = () => {
  page++;
  render();
};
function openGroup(g) {
  selected = g;
  $("title").textContent = keyText(g);
  $("status").textContent =
    statuses[g.status] +
    (g.bad
      ? " · Confira se a chave está preenchida. Para códigos numéricos do Excel, configure a largura em dígitos."
      : "");
  const evidence = $("evidence");
  evidence.replaceChildren();
  let i = 0;
  for (const r of rules) {
    if (r.type === "key") continue;
    const d = g.details[i++];
    const [a, b] = r.cols.map((k, s) => tables[s].names[k]);
    evidence.append(
      el("strong", a + " × " + b + (d ? " · B − A = " + d.diff : "")),
    );
  }
  g.rows.forEach((set, s) => {
    evidence.append(
      el(
        "h3",
        "AB"[s] +
          " · " +
          sources[s].file.name +
          (sources[s].sheetName ? " / " + sources[s].sheetName : "") +
          " · " +
          set.length +
          " registro(s)",
      ),
    );
    for (const row of set.slice(0, 50))
      evidence.append(
        el(
          "p",
          "Linha " +
            row.n +
            " · " +
            rules
              .map((r) => {
                const k = r.cols[s];
                return (
                  tables[s].names[k] +
                  " = " +
                  (display(row.values[k], r.type) || "∅")
                );
              })
              .join(" · "),
        ),
      );
    if (set.length > 50)
      evidence.append(el("p", "As demais linhas estão no relatório."));
  });
  $("decision").value = g.decision;
  $("note").value = g.note;
  $("detail").showModal();
}
$("cancel").onclick = () => $("detail").close();
$("save").onsubmit = (e) => {
  e.preventDefault();
  selected.note = $("note").value;
  selected.decision = $("decision").value;
  $("detail").close();
  render();
};
function* exportRows() {
  const fields = rules.filter((r) => r.type !== "key");
  const title = (r) => r.cols.map((k, s) => tables[s].names[k]).join(" / ");
  yield [
    "Grupo",
    "Chave",
    "Resultado",
    "Decisão",
    "Observação",
    "Fonte",
    "Arquivo",
    "Registro",
    "Aba",
    "Intervalo",
    ...rules.map(
      (r) =>
        title(r) +
        " (" +
        (types[r.type] ||
          (r.width ? "Chave " + r.width + " dígitos" : "Chave")) +
        ")",
    ),
    ...fields.map(
      (r) => "B − A · " + title(r) + (r.type === "decimal" ? " ±" + r.tol : ""),
    ),
  ];
  for (const [i, g] of groups.entries())
    for (const [s, set] of g.rows.entries())
      for (const row of set) {
        yield [
          i + 1,
          keyText(g),
          statuses[g.status],
          g.decision,
          g.note,
          "AB"[s],
          sources[s].file.name,
          row.n,
          sources[s].sheetName,
          describe(sources[s], tables[s]),
          ...rules.map((r) => display(row.values[r.cols[s]], r.type)),
          ...fields.map((_, j) => g.details[j]?.diff ?? ""),
        ];
      }
}
$("export").onclick = () =>
  guarded(() => {
    const link = el("a");
    link.href = URL.createObjectURL(report(exportRows()));
    link.download = "Confere.xlsx";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  });
$("restart").onclick = () => {
  if (confirm("Apagar esta revisão e começar outra?"))
    location.replace(location.pathname);
};
window.addEventListener("pageshow", (e) => {
  if (e.persisted) location.reload();
});
step(0);
