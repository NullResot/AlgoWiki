import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const source = readFileSync(new URL("../src/assets/theme.css", import.meta.url), "utf8");

function theme(id) {
  const start = source.indexOf('html[data-theme="' + id + '"] {');
  assert.ok(start >= 0);
  const block = source.slice(start, source.indexOf("}", start));
  return Object.fromEntries([...block.matchAll(/--([\w-]+):\s*(#[\da-f]{6});/gi)].map(([, key, color]) => [key, color]));
}

// WCAG 2.2 relative luminance for the opaque sRGB colors used below.
// https://www.w3.org/TR/WCAG22/#dfn-relative-luminance
function luminance(hex) {
  assert.match(hex || "", /^#[a-f0-9]{6}$/i);
  const channels = [1, 3, 5].map((start) => {
    const c = Number.parseInt(hex.slice(start, start + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

function checkText(text, background) {
  const [a, b] = [luminance(text), luminance(background)].sort((x, y) => x - y);
  assert.ok((b + 0.05) / (a + 0.05) >= 4.5, text + " on " + background);
}

test("the geek theme separates action text and selected control fills", () => {
  const colors = theme("geek");
  checkText(colors.accent, "#ffffff");
  checkText(colors.accent, colors.bg);
  checkText(colors.accent, "#fffbda");
  checkText(colors["accent-contrast"], colors["accent-fill"]);
});

test("small metadata keeps sufficient contrast on the academic paper background", () => {
  const colors = theme("academic");
  for (const key of ["muted", "text-quiet"]) {
    checkText(colors[key], colors.bg);
    checkText(colors[key], "#fefaf3");
  }
});

test("the small emergency announcement label remains legible in all four themes", () => {
  const defaults = theme("modern");
  for (const id of ["modern", "academic", "geek", "midnight"]) {
    const colors = { ...defaults, ...theme(id) };
    checkText(colors["surface-emergency-text"], colors["surface-emergency"]);
  }
});
