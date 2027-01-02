import assert from "node:assert/strict";
import test from "node:test";
import { JSDOM } from "jsdom";
import { observeMarkdownOverflow } from "../src/utils/markdownOverflow.js";
import { fragmentId, goToReadingTarget } from "../src/utils/motion.js";

test("an encoded section focuses its heading without adding a Tab stop or escaping a modal", () => {
  const { window } = new JSDOM('<h3 id="章节">章节</h3><div aria-modal="true"><button>关闭</button></div>');
  const doc = window.document;
  const heading = doc.getElementById(fragmentId("#" + encodeURIComponent("章节")));
  const visits = [];
  heading.scrollIntoView = (opts) => visits.push(opts.block);
  goToReadingTarget(heading);
  assert.equal(doc.activeElement, heading);
  assert.equal(heading.tabIndex, -1);
  const close = doc.querySelector("button");
  close.focus();
  goToReadingTarget(heading);
  assert.deepEqual(visits, ["start"]);
  assert.equal(doc.activeElement, close);
  assert.equal(fragmentId("#开销100%"), "开销100%");
  window.close();
});

function block(doc, tag, width, className = "") {
  const el = doc.createElement(tag);
  el.className = className;
  el.style.overflowX = "auto";
  Object.defineProperties(el, {
    clientWidth: { value: 290, writable: true },
    scrollWidth: { value: width, writable: true },
  });
  doc.body.appendChild(el);
  return el;
}

test("only overflowing blocks become tab stops and wide screens restore author markup", () => {
  const { window } = new JSDOM();
  const doc = window.document;
  const math = block(doc, "span", 412, "katex-display");
  const code = block(doc, "pre", 290);
  const table = block(doc, "table", 467);
  table.setAttribute("aria-label", "参加学校");
  const original = doc.body.innerHTML;
  const stop = observeMarkdownOverflow(doc.body);
  assert.equal(math.tabIndex, 0);
  assert.match(math.getAttribute("aria-label"), /公式/);
  assert.equal(code.tabIndex, -1);
  assert.equal(table.tabIndex, 0);
  assert.equal(table.getAttribute("aria-label"), "参加学校");
  assert.equal(table.hasAttribute("role"), false);
  code.scrollWidth = 420;
  math.clientWidth = 425;
  window.dispatchEvent(new window.Event("resize"));
  assert.equal(code.tabIndex, 0);
  assert.equal(math.hasAttribute("tabindex"), false);
  assert.equal(math.hasAttribute("aria-label"), false);
  stop();
  window.dispatchEvent(new window.Event("resize"));
  assert.equal(doc.body.innerHTML, original);
  window.close();
});

test("observe formula and font size changes without taking over existing focus targets", () => {
  const { window } = new JSDOM();
  const doc = window.document;
  doc.fonts = new window.EventTarget();
  const observed = new Set();
  let update;
  window.ResizeObserver = class {
    constructor(callback) { update = callback; }
    observe(el) { observed.add(el); }
    disconnect() { observed.clear(); }
  };
  const formula = block(doc, "span", 290, "katex-display");
  formula.innerHTML = '<span class="katex">n</span>';
  const managed = block(doc, "pre", 480);
  managed.tabIndex = -1;
  const table = block(doc, "table", 480);
  table.style.overflowX = "hidden";
  const stop = observeMarkdownOverflow(doc.body);
  assert.ok(observed.has(formula.firstChild));
  assert.ok(!observed.has(managed));
  update();
  assert.equal(formula.tabIndex, -1);
  assert.equal(table.tabIndex, -1);
  formula.scrollWidth = 353;
  doc.fonts.dispatchEvent(new window.Event("loadingdone"));
  assert.equal(formula.tabIndex, 0);
  stop();
  doc.fonts.dispatchEvent(new window.Event("loadingdone"));
  assert.equal(observed.size, 0);
  assert.equal(formula.tabIndex, -1);
  assert.equal(managed.getAttribute("tabindex"), "-1");
  window.close();
});
