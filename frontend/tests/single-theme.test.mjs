import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

test("navigation and pulse route share the same fixed palette", () => {
  for (const path of ["App.vue", "components/TopNav.vue", "assets/theme.css"]) {
    const source = readFileSync(new URL("../src/" + path, import.meta.url), "utf8");
    assert.doesNotMatch(source, /data-theme|useThemeStore|theme-toggle|beginTemporaryTheme/);
  }
});

test("Nuxt UI owns the palette and radii", () => {
  const css = readFileSync(new URL("../src/assets/ui.css", import.meta.url), "utf8");
  assert.ok(css.includes('@import "@nuxt/ui"'));
  assert.ok(css.includes("--ui-primary: var(--ui-color-primary-600)"));
  assert.ok(css.includes("--radius-md: calc(var(--ui-radius)"));
});

test("the reader keeps a single outline for standalone and embedded articles", () => {
  const page = readFileSync(new URL("../src/pages/ArticlePage.vue", import.meta.url), "utf8");
  assert.equal(page.match(/<CircuitToc\b/g)?.length, 1);
  assert.match(page, /<CircuitToc v-if="tocVisibleItems.length"/);
  assert.match(page, /@jump="scrollToArticleAnchor"/);
});
