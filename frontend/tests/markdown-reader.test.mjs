import assert from "node:assert/strict";
import test from "node:test";
import { JSDOM } from "jsdom";

const dom = new JSDOM("<!doctype html><html><body></body></html>", { url: "https://test.algowiki.cn/" });
globalThis.window = dom.window;
globalThis.document = dom.window.document;
globalThis.DOMParser = dom.window.DOMParser;
const { markdownFeatures, readerFor } = await import("../src/services/markdownReader.js");
const { renderMarkdown, renderInlineMarkdown, sanitizeArticleHtml } = await import("../src/services/markdown.js");

test("style values keep valid table alignment and formula dimensions without markup", () => {
  const table = sanitizeArticleHtml('<table><tr><td style="text-align:center">公式</td></tr></table>');
  assert.match(table, /text-align:\s*center/);
  const span = sanitizeArticleHtml('<span class="katex" style="height:1.5em;color:blue&gt;">x</span>');
  assert.match(span, /height:\s*1.5em/);
  assert.doesNotMatch(span, /color:/);
  assert.match(renderMarkdown("$a+b$"), /class="katex"/);
});

test("only request features for the configured fences and math delimiters", () => {
  assert.deepEqual(markdownFeatures("普通公告 **强调** [链接](/wiki/1)"), { math: false, code: false });
  for (const source of ["$n$", "$$1$$", "\\[1\\]", "\\(x\\)", "\\begin{matrix}x\\end{matrix}"]) {
    assert.deepEqual(markdownFeatures(source), { math: true, code: false });
  }
  assert.deepEqual(markdownFeatures("~~~python\nprint(1)\n~~~"), { math: false, code: true });
  assert.deepEqual(markdownFeatures("\x60\x60\x60cpp\nint x;\n\x60\x60\x60\n$x$"), { math: true, code: true });
});

test("normal reading and editing retain the same content, links, formulas, code and sanitization", async () => {
  for (const source of [
    "## 入门\n\n[练习](/training/start)\n\n![示意图](assets/38.png)",
    "表头 | 数量\n---|---\n练习 | 3\n",
    "求和 $n^2$",
    "\\[x+1\\]",
    "~~~cpp\nint main() { return 0; }\n~~~",
    "$n$\n\n\x60\x60\x60python\nprint(42)\n\x60\x60\x60",
  ]) {
    const reader = await readerFor(source);
    assert.equal(reader.degraded, undefined);
    assert.equal(reader.renderMarkdown(source), renderMarkdown(source));
    assert.equal(reader.renderInlineMarkdown(source), renderInlineMarkdown(source));
  }
});

test("the reader can choose features from a separate summary and caches no document", async () => {
  const a = await readerFor("普通正文", "$x$");
  assert.ok(a === await readerFor("$y$"));
  assert.ok(a !== await readerFor("普通正文"));
  assert.match(a.renderInlineMarkdown("$x$"), /class="katex"/);
  assert.doesNotMatch(a.renderMarkdown("另一篇文章"), /katex|普通正文/);
});
