import assert from "node:assert/strict";
import test from "node:test";
import { JSDOM } from "jsdom";
import { indexGlossary, lookupTerms, sharedTerm } from "../src/utils/glossary.js";

const examples = `
  <h2 id="user-content-heading-common">常见术语</h2>
  <h3>缩写</h3>
  <table>
    <thead><tr><th>缩写</th><th>全称</th><th>中文</th><th>简要说明</th></tr></thead>
    <tbody>
      <tr><td><strong>ACM</strong></td><td>Computing Machinery</td><td>计算机协会</td><td>专业组织</td></tr>
      <tr><td>AC</td><td>Accepted</td><td>接受</td><td>常见评测状态</td></tr>
    </tbody>
  </table>
  <h3>黑话</h3>
  <table>
    <thead><tr><th>黑话</th><th>说明</th></tr></thead>
    <tbody>
      <tr><td>vp</td><td><a href="/wiki">Virtual participation</a>，模拟比赛。</td></tr>
      <tr><td>rp++</td><td>祝福</td></tr>
    </tbody>
  </table>`;

function article(html = examples) {
  return new JSDOM("<article>" + html + "</article>").window.document.querySelector("article");
}

test("a glossary keeps original rows, heading IDs, inline links and table relationships", () => {
  const root = article();
  const text = root.textContent;
  const entries = indexGlossary(root, "常见术语");
  assert.equal(entries.length, 4);
  assert.equal(root.textContent, text);
  assert.equal(root.querySelector(".glossary-anchor").id, "user-content-heading-common");
  assert.equal(root.querySelectorAll(".glossary-abbreviations [role=columnheader]").length, 4);
  assert.equal(root.querySelectorAll(".glossary-terms [role=rowheader]").length, 2);
  assert.equal(entries[2].row.querySelector("a").getAttribute("href"), "/wiki");
  assert.equal(entries[2].description, "Virtual participation，模拟比赛。");
  assert.equal(entries[2].row.tabIndex, -1);
  entries[2].row.focus();
  assert.equal(root.ownerDocument.activeElement, entries[2].row);
  assert.equal(indexGlossary(root, "常见术语").length, entries.length);
});

test("lookups prefer acronyms over substrings and preserve punctuation and full-width input", () => {
  const entries = indexGlossary(article(), "常见术语");
  const terms = query => lookupTerms(entries, query).map(item => item.term);
  assert.deepEqual(terms("ac"), ["AC", "ACM"]);
  assert.deepEqual(terms(" ＶＰ "), ["vp"]);
  assert.deepEqual(terms("virtualparticipation"), ["vp"]);
  assert.deepEqual(terms("模拟"), ["vp"]);
  assert.deepEqual(terms("rp++"), ["rp++"]);
  assert.deepEqual(terms(".*"), []);
  assert.deepEqual(terms(" "), []);
  assert.deepEqual(terms("不存在"), []);
  assert.equal(sharedTerm(entries, " ＶＰ "), "vp");
  assert.equal(sharedTerm(entries, "RP++"), "rp++");
  assert.equal(sharedTerm(entries, "关于VP"), "");
  assert.equal(sharedTerm(entries, ["vp"]), "");
  assert.equal(sharedTerm(entries, "模拟"), "");
});

test("other tables, merged cells, nested data and unrelated titles are left alone", () => {
  const root = article(examples.replace("常见术语", "另一个标题").replace("简要说明", "获奖比例")
    .replace("<td>rp++", '<td colspan="2">rp++'));
  const before = root.innerHTML;
  assert.deepEqual(indexGlossary(root, "常见术语"), []);
  assert.equal(root.innerHTML, before);
  assert.deepEqual(indexGlossary(article("<blockquote>" + examples + "</blockquote>"), "常见术语"), []);
  assert.deepEqual(indexGlossary(null, ""), []);
});
