import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

import {
  MCP_DOC_FALLBACK_MARKDOWN,
  MCP_DOC_KEY,
  MCP_DOC_LABEL,
  MCP_DOC_SLUG,
  MCP_TOOL_CATALOG,
  buildMcpClientSnippets,
  resolveMcpEndpointUrl,
} from "../src/data/mcpDocs.js";

const projectRoot = new URL("../../", import.meta.url);

test("resolveMcpEndpointUrl derives live /api/mcp URL from site origin", () => {
  assert.equal(
    resolveMcpEndpointUrl("https://www.algowiki.cn/"),
    "https://www.algowiki.cn/api/mcp",
  );
  assert.equal(
    resolveMcpEndpointUrl("http://127.0.0.1:5173"),
    "http://127.0.0.1:5173/api/mcp",
  );
  assert.equal(resolveMcpEndpointUrl(""), "/api/mcp");
  assert.equal(resolveMcpEndpointUrl("not-a-url"), "/api/mcp");
});

test("buildMcpClientSnippets generates valid JSON configs and curl command with live URL", () => {
  const endpoint = "https://www.algowiki.cn/api/mcp";
  const snippets = buildMcpClientSnippets(endpoint);
  assert.equal(snippets.length, 3);

  const generic = snippets.find((item) => item.id === "generic");
  assert.ok(generic);
  const genericParsed = JSON.parse(generic.code);
  assert.equal(genericParsed.mcpServers.algowiki.url, endpoint);

  const explicitHttp = snippets.find((item) => item.id === "explicit-http");
  assert.ok(explicitHttp);
  const explicitParsed = JSON.parse(explicitHttp.code);
  assert.equal(explicitParsed.mcpServers.algowiki.type, "http");
  assert.equal(explicitParsed.mcpServers.algowiki.url, endpoint);

  const curl = snippets.find((item) => item.id === "curl");
  assert.ok(curl);
  assert.match(curl.code, /https:\/\/www\.algowiki\.cn\/api\/mcp/);
  assert.match(curl.code, /"method":"tools\/list"/);
});

test("MCP_TOOL_CATALOG covers all 11 public read-only backend tools", () => {
  const names = MCP_TOOL_CATALOG.map((item) => item.name);
  assert.deepEqual(names, [
    "list_wiki_categories",
    "list_articles",
    "get_article",
    "list_trick_terms",
    "list_tricks",
    "get_random_tricks",
    "list_practice_links",
    "list_upcoming_competition_schedules",
    "list_competition_notices",
    "get_competition_notice",
    "search_algowiki",
  ]);
  for (const name of names) {
    assert.ok(
      MCP_DOC_FALLBACK_MARKDOWN.includes(`\`${name}\``),
      `Fallback markdown should document ${name}`,
    );
  }
});

test("Documents page registers MCP接口 subpage and accessible McpDocsPanel", async () => {
  assert.equal(MCP_DOC_KEY, "mcp-api");
  assert.equal(MCP_DOC_SLUG, "mcp-api");
  assert.equal(MCP_DOC_LABEL, "MCP接口");

  const docNavSource = await readFile(
    new URL("frontend/src/composables/useDocumentNav.js", projectRoot),
    "utf8",
  );
  assert.match(docNavSource, /key:\s*"mcp-api"/);
  assert.match(docNavSource, /title:\s*"MCP接口"/);

  const extraPageSource = await readFile(
    new URL("frontend/src/pages/ExtraPage.vue", projectRoot),
    "utf8",
  );
  assert.match(extraPageSource, /import McpDocsPanel from "\.\.\/components\/McpDocsPanel\.vue"/);
  assert.match(extraPageSource, /<McpDocsPanel v-if="isMcpDoc" \/>/);

  const panelSource = await readFile(
    new URL("frontend/src/components/McpDocsPanel.vue", projectRoot),
    "utf8",
  );
  assert.match(panelSource, /role="tablist"/);
  assert.match(panelSource, /role="tab"/);
  assert.match(panelSource, /role="tabpanel"/);
  assert.match(panelSource, /role="status"/);
  assert.match(panelSource, /hidden="until-found"|'until-found'/);
  assert.match(panelSource, /\.mcp-tabpanels > \[hidden\]\s*\{[^}]*pointer-events:\s*none/);
  assert.match(panelSource, /:aria-controls="\x60mcp-panel-/);
  assert.match(panelSource, /navigator\.clipboard\?\.writeText/);
});
