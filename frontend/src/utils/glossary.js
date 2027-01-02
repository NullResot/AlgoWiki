// Only enhance known text glossaries. Other articles may use tables as matrices,
// or contain merged cells where it would be misleading to relabel the columns.
function schema(table) {
  const head = table.tHead;
  if (head?.rows.length !== 1 || table.tBodies.length !== 1 || table.tFoot || table.querySelector("table")) return "";
  const headers = [...head.rows[0].cells].map(cell => cell.textContent.trim());
  if (headers.length === 4 && headers[0] === "缩写" && headers[1] === "全称"
      && headers[2] === "中文" && ["说明", "简要说明"].includes(headers[3])) return "abbreviations";
  if (headers.length === 2 && ["黑话", "术语", "缩写"].includes(headers[0])
      && ["释义", "说明", "解释"].includes(headers[1])) return "terms";
  return "";
}

function key(text) {
  return text.normalize("NFKC").toLowerCase().replace(/\s+/gu, "");
}

export function sharedTerm(entries, value) {
  if (typeof value !== "string" || !value.trim() || value.length > 80) return "";
  const wanted = value.trim().normalize("NFKC").toLowerCase();
  return entries.find(entry => entry.term.normalize("NFKC").toLowerCase() === wanted)?.term || "";
}

/** Work on the final, sanitized reader DOM. Never rewrite an author's Markdown. */
export function indexGlossary(root, title) {
  const entries = [];
  if (!root) return entries;
  for (const table of root.querySelectorAll(":scope > table")) {
    const kind = schema(table);
    if (!kind) continue;
    const columns = table.tHead.rows[0].cells.length;
    const rows = [...table.tBodies[0].rows];
    if (!rows.length || [...table.rows].some(row => row.cells.length !== columns
      || [...row.cells].some(cell => cell.colSpan !== 1 || cell.rowSpan !== 1))) continue;

    table.classList.add("glossary-" + kind);
    // Retain table semantics when a narrow screen uses grid for the long rows.
    table.setAttribute("role", "table");
    table.tHead.setAttribute("role", "rowgroup");
    table.tBodies[0].setAttribute("role", "rowgroup");
    for (const row of table.rows) {
      row.setAttribute("role", "row");
      for (const cell of row.cells) {
        const header = row.parentElement === table.tHead;
        cell.setAttribute("role", header ? "columnheader" : cell.cellIndex ? "cell" : "rowheader");
      }
    }
    for (const row of rows) {
      const cells = [...row.cells].map(cell => cell.textContent.trim());
      if (!cells[0]) continue;
      row.tabIndex = -1;
      entries.push({
        index: entries.length,
        row,
        term: cells[0],
        description: cells.slice(1).filter(Boolean).join(" · "),
        keys: cells.map(key),
      });
    }
  }
  const first = root.firstElementChild;
  if (entries.length && first?.matches("h1, h2") && !first.childElementCount && first.textContent.trim() === title) {
    first.classList.add("glossary-anchor");
  }
  return entries;
}

export function lookupTerms(entries, query) {
  const word = key(query);
  if (!word) return [];
  const exact = [], terms = [], definitions = [];
  for (const entry of entries) {
    const [term, ...other] = entry.keys;
    if (term === word) exact.push(entry);
    else if (term.includes(word)) terms.push(entry);
    else if (other.some(text => text.includes(word))) definitions.push(entry);
  }
  return [...exact, ...terms, ...definitions];
}
