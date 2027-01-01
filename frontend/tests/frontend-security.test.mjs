import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { JSDOM } from "jsdom";
import { AxiosHeaders } from "axios";
import { createPinia, setActivePinia } from "pinia";

const dom = new JSDOM("<!doctype html><html><body></body></html>", {
  url: "https://test.algowiki.cn/",
});
globalThis.window = dom.window;
globalThis.document = dom.window.document;
globalThis.localStorage = dom.window.localStorage;
globalThis.sessionStorage = dom.window.sessionStorage;
globalThis.DOMParser = dom.window.DOMParser;
globalThis.CustomEvent = dom.window.CustomEvent;
globalThis.StorageEvent = dom.window.StorageEvent;

const {
  normalizeExternalHttpUrl,
  sanitizeHref,
  sanitizeInternalPath,
} = await import("../src/utils/url.js");
const { resolveSafeRedirect } = await import("../src/utils/format.js");
const {
  ARTICLE_HEADING_ID_PREFIX,
  renderInlineMarkdown,
  renderMarkdown,
  sanitizeArticleHtml,
} = await import("../src/services/markdown.js");
const { initAuthStorageSync, useAuthStore } = await import("../src/stores/auth.js");
const { default: api } = await import("../src/services/api.js");

test("sanitizeHref strictly permits http, https, and safe single-slash relative paths", () => {
  assert.equal(sanitizeHref("https://codeforces.com/contest/1000"), "https://codeforces.com/contest/1000");
  assert.equal(sanitizeHref("http://example.com/path?a=1#frag"), "http://example.com/path?a=1#frag");
  assert.equal(sanitizeHref("/wiki/42?tab=1#heading-intro"), "/wiki/42?tab=1#heading-intro");
  assert.equal(sanitizeHref("/wiki/42", { allowRelative: false }), "");

  const unsafeInputs = [
    "",
    "   ",
    "javascript:alert(1)",
    "JAVASCRIPT:alert(1)",
    "java\tscript:alert(1)",
    "java\nscript:alert(1)",
    "data:text/html,<script>alert(1)</script>",
    "vbscript:msgbox(1)",
    "file:///etc/passwd",
    "//evil.com/phish",
    "///evil.com/phish",
    "/\\evil.com/phish",
    "/\\/evil.com/phish",
    "\\evil.com",
    "/wiki\\evil",
    "http:evil.com",
    "https:evil.com",
    "ftp://example.com/file",
  ];
  for (const input of unsafeInputs) {
    assert.equal(sanitizeHref(input), "", `expected sanitizeHref(${JSON.stringify(input)}) to be rejected`);
  }
});

test("normalizeExternalHttpUrl upgrades bare domains safely and rejects non-http protocols", () => {
  assert.equal(normalizeExternalHttpUrl("codeforces.com"), "https://codeforces.com/");
  assert.equal(normalizeExternalHttpUrl("https://acmer.info/"), "https://acmer.info/");
  assert.equal(normalizeExternalHttpUrl("javascript://comment%0aalert(1)"), "");
  assert.equal(normalizeExternalHttpUrl("data:text/html,hi"), "");
  assert.equal(normalizeExternalHttpUrl("file:///etc/passwd"), "");
  assert.equal(normalizeExternalHttpUrl("//evil.com"), "");
  assert.equal(normalizeExternalHttpUrl("/\\evil.com"), "");
  assert.equal(normalizeExternalHttpUrl("/relative/path"), "");
});

test("resolveSafeRedirect and sanitizeInternalPath block open-redirect bypasses", () => {
  assert.equal(sanitizeInternalPath("/wiki/12?tab=1#heading-a"), "/wiki/12?tab=1#heading-a");
  assert.equal(sanitizeInternalPath("//evil.com"), "");
  assert.equal(sanitizeInternalPath("/\\evil.com"), "");
  assert.equal(sanitizeInternalPath("https://evil.com"), "");

  assert.equal(resolveSafeRedirect("/profile?tab=security"), "/profile?tab=security");
  assert.equal(resolveSafeRedirect("/wiki/10#heading-intro"), "/wiki/10#heading-intro");
  assert.equal(resolveSafeRedirect("/auth"), null);
  assert.equal(resolveSafeRedirect("/auth?mode=register"), null);
  assert.equal(resolveSafeRedirect("//evil.com"), null);
  assert.equal(resolveSafeRedirect("/\\evil.com"), null);
  assert.equal(resolveSafeRedirect("/\\/evil.com"), null);
  assert.equal(resolveSafeRedirect("https://evil.com/login"), null);
  assert.equal(resolveSafeRedirect("javascript:alert(1)"), null);
  assert.equal(resolveSafeRedirect("/\t/evil.com"), null);
});

test("markdown sanitizer fails closed when window is unavailable", () => {
  const savedWindow = globalThis.window;
  try {
    globalThis.window = undefined;
    assert.equal(renderMarkdown("<script>alert(1)</script>hello"), "");
    assert.equal(renderInlineMarkdown('<img src=x onerror="alert(1)">hello'), "");
    assert.equal(sanitizeArticleHtml("<p>hello</p>"), "");
  } finally {
    globalThis.window = savedWindow;
  }
});

test("markdown sanitizer blocks DOM clobbering, dangerous inline styles, and unsafe SVG while preserving KaTeX", () => {
  // 1. DOM Clobbering protection (SANITIZE_NAMED_PROPS)
  const clobbered = renderMarkdown('<a id="location" name="cookie" href="https://example.com">link</a>');
  assert.doesNotMatch(clobbered, /\bid="location"/i);
  assert.doesNotMatch(clobbered, /\bname="cookie"/i);
  assert.match(clobbered, /id="user-content-location"/);

  // 2. Non-KaTeX inline style stripped (blocks UI redressing / CSS tracking)
  const styled = renderMarkdown(
    '<div style="position:fixed;inset:0;z-index:9999;background-image:url(https://evil.com/t.png);opacity:0;pointer-events:none">overlay</div>',
  );
  assert.doesNotMatch(styled, /position\s*:\s*fixed|z-index|inset|background-image|url\(|opacity|pointer-events/i);
  assert.doesNotMatch(styled, /\sstyle=/i);

  // 3. Spoofed .katex element still cannot smuggle dangerous CSS properties
  const spoofedKatex = renderMarkdown(
    '<span class="katex" style="position:fixed;z-index:9999;inset:0;background-image:url(https://evil.com/a);transform:scale(9);clip-path:inset(0);opacity:0;pointer-events:none;width:100vw;color:red">x</span>',
  );
  assert.doesNotMatch(spoofedKatex, /position\s*:\s*fixed|z-index|inset|background-image|url\(|transform|clip-path|opacity|pointer-events|100vw/i);

  // 4. Legitimate KaTeX math rendering (including inline styles and math SVG) is preserved
  const mathOutput = renderMarkdown(
    "Inline $\\frac{a+b}{c+d}$ and block:\n\n$$\\sqrt{x^2 + y^2} + \\color{red}{\\sum_{i=1}^{n} i}$$",
  );
  assert.match(mathOutput, /class="katex"/);
  assert.match(mathOutput, /<math[\s>]/);
  assert.match(mathOutput, /style="[^"]*(?:height|top|color)[^"]*"/);
  assert.match(mathOutput, /<svg[\s>]/);

  // 5. Markdown table alignment style preserved safely
  const tableOutput = renderMarkdown("| A | B |\n| :---: | ---: |\n| 1 | 2 |");
  assert.match(tableOutput, /text-align:center/);
  assert.match(tableOutput, /text-align:right/);

  // 6. Dangerous SVG tags & attributes stripped
  const svgAttack = renderMarkdown(
    '<svg><foreignObject><body onload="alert(1)">x</body></foreignObject><animate attributeName="href" to="javascript:alert(1)" /><set attributeName="onmouseover" to="alert(1)" /><script>alert(1)</script><use href="https://evil.com/x.svg#id" xlink:href="https://evil.com/x.svg#id"></use><a href="javascript:alert(1)"><text>boom</text></a></svg>',
  );
  assert.doesNotMatch(svgAttack, /foreignobject|<animate\b|<set\b|<script\b|<use\b|xlink:href|javascript:|onload|onmouseover/i);

  // 7. Unsafe links & SVG data images in markdown are stripped
  const badLinks = renderMarkdown(
    '[proto](//evil.com) [slash](/\\evil.com) <img src="data:image/svg+xml,<svg onload=alert(1)>">',
  );
  assert.doesNotMatch(badLinks, /href="\/\/evil\.com"|href="\/\\evil\.com"|data:image\/svg\+xml/i);

  // 8. sanitizeArticleHtml preserves prefixed heading IDs idempotently while prefixing arbitrary IDs
  const articleHtml = sanitizeArticleHtml(
    `<h2 id="${ARTICLE_HEADING_ID_PREFIX}intro">Intro</h2><h3 id="${ARTICLE_HEADING_ID_PREFIX}article-7-sub">Sub</h3><a id="location">x</a>`,
  );
  assert.match(articleHtml, /id="user-content-heading-intro"/);
  assert.match(articleHtml, /id="user-content-heading-article-7-sub"/);
  assert.doesNotMatch(articleHtml, /user-content-user-content-/);
  assert.doesNotMatch(articleHtml, /\bid="location"/);
  assert.match(articleHtml, /id="user-content-location"/);
});

test("auth clearAuth removes user-scoped storage and initAuthStorageSync syncs logout across tabs", () => {
  localStorage.clear();
  sessionStorage.clear();
  setActivePinia(createPinia());

  localStorage.setItem("algowiki_token", "tok-123");
  localStorage.setItem("algowiki_user", JSON.stringify({ id: 7, username: "alice", role: "admin" }));
  localStorage.setItem("algowiki_assistant_session_id_v1", "assistant-sess-1");
  localStorage.setItem("algowiki_qa_question_draft_7", '{"title":"secret"}');
  localStorage.setItem("algowiki_qa_answer_draft_7_99", '{"content_md":"secret"}');
  localStorage.setItem("announcement_banner_user_7_1", "1");
  localStorage.setItem("algowiki_warmup_user_7", '{"id":"P5710","level":"start"}');
  localStorage.setItem("algowiki_warmup_guest", '{"id":"P5720","level":"start"}');
  localStorage.setItem("algowiki-theme", "midnight");
  sessionStorage.setItem("algowiki_phone_verification_prompted", "1");

  const auth = useAuthStore();
  auth.applyAuth("tok-123", { id: 7, username: "alice", role: "admin" });
  auth.clearAuth();

  assert.equal(auth.token, "");
  assert.equal(auth.user, null);
  assert.equal(auth.sessionVerified, false);
  assert.equal(localStorage.getItem("algowiki_token"), null);
  assert.equal(localStorage.getItem("algowiki_user"), null);
  assert.equal(localStorage.getItem("algowiki_assistant_session_id_v1"), null);
  assert.equal(localStorage.getItem("algowiki_qa_question_draft_7"), null);
  assert.equal(localStorage.getItem("algowiki_qa_answer_draft_7_99"), null);
  assert.equal(localStorage.getItem("announcement_banner_user_7_1"), null);
  assert.equal(localStorage.getItem("algowiki_warmup_user_7"), null);
  assert.ok(localStorage.getItem("algowiki_warmup_guest"));
  assert.equal(sessionStorage.getItem("algowiki_phone_verification_prompted"), null);
  // Device UI theme preference stays intact.
  assert.equal(localStorage.getItem("algowiki-theme"), "midnight");

  // Multi-tab storage sync test
  auth.applyAuth("tok-456", { id: 8, username: "bob", role: "admin" });
  const replacedTargets = [];
  const mockRouter = {
    currentRoute: {
      value: {
        fullPath: "/manage/users?page=2",
        meta: { requiresManager: true },
      },
    },
    replace(target) {
      replacedTargets.push(target);
      return Promise.resolve();
    },
  };

  const cleanup = initAuthStorageSync(mockRouter);
  try {
    localStorage.removeItem("algowiki_token");
    localStorage.removeItem("algowiki_user");
    window.dispatchEvent(
      new StorageEvent("storage", {
        key: "algowiki_token",
        oldValue: "tok-456",
        newValue: null,
        storageArea: localStorage,
      }),
    );

    assert.equal(auth.isAuthenticated, false);
    assert.equal(auth.user, null);
    assert.deepEqual(replacedTargets, [
      { name: "auth", query: { redirect: "/manage/users?page=2" } },
    ]);
  } finally {
    cleanup();
    localStorage.clear();
    sessionStorage.clear();
  }
});

test("a delayed session check cannot sign out the account that replaced it", async () => {
  localStorage.clear();
  setActivePinia(createPinia());
  const auth = useAuthStore();
  auth.applyAuth("prior-session", { id: 3, username: "previous" });
  auth.sessionVerified = false;
  const adapter = api.defaults.adapter;
  try {
    api.defaults.adapter = async (config) => {
      assert.equal(config.params.view, "session");
      auth.applyAuth("current-session", { id: 4, username: "current" });
      const error = new Error("Session expired");
      error.config = config;
      error.response = { status: 401, headers: {}, data: {} };
      throw error;
    };
    await auth.verifySession().catch(() => auth.clearAuth());
    assert.equal(auth.user?.id, 4);
    assert.equal(auth.token, "current-session");
    assert.equal(localStorage.getItem("algowiki_token"), "current-session");
  } finally {
    api.defaults.adapter = adapter;
    auth.clearAuth();
  }
});

test("api 401 interceptor handles AxiosHeaders and dispatches auth-invalid even if localStorage was cleared", async () => {
  localStorage.clear();
  const seenConfigs = [];
  let invalidEvents = 0;
  const onInvalid = () => {
    invalidEvents += 1;
  };
  window.addEventListener("algowiki:auth-invalid", onInvalid);

  const originalAdapter = api.defaults.adapter;
  let callCount = 0;
  api.defaults.adapter = async (config) => {
    callCount += 1;
    seenConfigs.push({
      authHeader: AxiosHeaders.from(config.headers).get("Authorization"),
      retryWithoutAuth: Boolean(config.__retryWithoutAuth),
    });
    if (callCount === 1) {
      // Simulate another tab clearing localStorage while this request was in flight.
      localStorage.removeItem("algowiki_token");
      const err = new Error("Unauthorized");
      err.config = config;
      err.response = { status: 401, data: { detail: "Invalid token." }, headers: {} };
      throw err;
    }
    return { status: 200, statusText: "OK", headers: {}, config, data: { ok: true } };
  };

  try {
    localStorage.setItem("algowiki_token", "stale-tok");
    const response = await api.get("/public-endpoint/");
    assert.equal(response.data.ok, true);
    assert.equal(invalidEvents, 1);
    assert.equal(seenConfigs.length, 2);
    assert.equal(seenConfigs[0].authHeader, "Token stale-tok");
    assert.equal(seenConfigs[1].authHeader, undefined);
    assert.equal(seenConfigs[1].retryWithoutAuth, true);
  } finally {
    api.defaults.adapter = originalAdapter;
    window.removeEventListener("algowiki:auth-invalid", onInvalid);
    localStorage.clear();
  }
});

test("frontend security guardrails remain wired in components and router", async () => {
  const [articlePage, routerSource, profilePage, assistantSource, secondaryCaptcha] = await Promise.all([
    readFile(new URL("../src/pages/ArticlePage.vue", import.meta.url), "utf8"),
    readFile(new URL("../src/router/index.js", import.meta.url), "utf8"),
    readFile(new URL("../src/pages/ProfilePage.vue", import.meta.url), "utf8"),
    readFile(new URL("../src/components/ChatAssistantLauncher.vue", import.meta.url), "utf8"),
    readFile(new URL("../src/components/captcha/SecondaryCaptchaWidget.vue", import.meta.url), "utf8"),
  ]);

  assert.match(articlePage, /ARTICLE_HEADING_ID_PREFIX/);
  assert.match(articlePage, /sanitizeArticleHtml\(root\.innerHTML\)/);

  assert.match(routerSource, /name:\s*"manage-site-visits"[^}]*requiresSuperAdmin:\s*true/);
  assert.match(routerSource, /await auth\.verifySession\(\)/);
  assert.match(routerSource, /to\.meta\.requiresSuperAdmin && !auth\.isSuperAdmin/);
  assert.doesNotMatch(routerSource, /\/site-visits\/track\/"[\s\S]{0,60}to\.fullPath/);

  assert.match(profilePage, /<section\s+v-if="activeTab === 'admin' && auth\.isManager"[^>]*id="profile-admin"/);
  assert.doesNotMatch(profilePage, /<section\s+v-show="[^"]*auth\.isManager"[^>]*id="profile-admin"/);

  assert.match(assistantSource, /getCaptchaProof\("assistant_chat"\)/);
  assert.match(assistantSource, /captcha,/);
  assert.match(assistantSource, /currentPath\.startsWith\("\/manage"\)/);
  assert.match(assistantSource, /sanitizeHref\(/);

  assert.match(secondaryCaptcha, /if \(import\.meta\.env\.DEV\)/);
});
