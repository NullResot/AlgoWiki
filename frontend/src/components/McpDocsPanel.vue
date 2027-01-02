<template>
  <section class="mcp-panel" aria-label="MCP 接口快速接入">
    <div class="mcp-card mcp-endpoint-card">
      <div class="mcp-card-top">
        <div class="mcp-card-heading">
          <span class="mcp-kicker">Streamable HTTP · JSON-RPC 2.0</span>
          <h2 class="mcp-title">一键复制 MCP 接口地址</h2>
        </div>
        <div class="mcp-badges" aria-label="接口特性">
          <span class="mcp-badge">只读公开</span>
          <span class="mcp-badge">无需登录</span>
          <span class="mcp-badge">11 个工具</span>
          <span class="mcp-badge">60 次/分限流</span>
        </div>
      </div>

      <div class="mcp-endpoint-bar">
        <code id="mcp-endpoint-url" class="mcp-endpoint-url">{{ endpointUrl }}</code>
        <span class="mcp-copy-wrap">
          <button
            type="button"
            class="btn btn-accent mcp-copy-btn"
            :data-copied="copyStates.endpoint === 'copied' ? '' : null"
            :data-failed="copyStates.endpoint === 'failed' ? '' : null"
            @click="copyPayload('endpoint', endpointUrl, 'MCP 接口地址')"
          >
            <svg
              v-if="copyStates.endpoint === 'copied'"
              class="mcp-copy-icon"
              viewBox="0 0 16 16"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M3.2 8.5 6.4 11.6 12.8 4.8"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
            <svg
              v-else
              class="mcp-copy-icon"
              viewBox="0 0 16 16"
              fill="none"
              aria-hidden="true"
            >
              <rect
                x="5.5"
                y="5.5"
                width="8"
                height="8"
                rx="1.6"
                stroke="currentColor"
                stroke-width="1.4"
              />
              <path
                d="M3.5 10.5H3a1.5 1.5 0 0 1-1.5-1.5V3A1.5 1.5 0 0 1 3 1.5h6A1.5 1.5 0 0 1 10.5 3v.5"
                stroke="currentColor"
                stroke-width="1.4"
                stroke-linecap="round"
              />
            </svg>
            <span>{{ copyButtonLabel("endpoint", "复制地址") }}</span>
          </button>
          <span
            class="mcp-copy-status"
            :class="{ 'is-visible': Boolean(copyAnnouncements.endpoint) }"
            role="status"
          >
            {{ copyAnnouncements.endpoint }}
          </span>
        </span>
      </div>
    </div>

    <div class="mcp-card mcp-config-card">
      <div class="mcp-tabs-header">
        <div
          ref="tablistRef"
          class="mcp-tablist"
          role="tablist"
          aria-label="MCP 客户端配置示例"
        >
          <button
            v-for="(snippet, index) in snippets"
            :key="snippet.id"
            :id="`mcp-tab-${snippet.id}`"
            ref="tabButtonRefs"
            type="button"
            role="tab"
            class="mcp-tab"
            :aria-controls="`mcp-panel-${snippet.id}`"
            :aria-selected="activeTabId === snippet.id ? 'true' : 'false'"
            :tabindex="activeTabId === snippet.id ? 0 : -1"
            @click="selectTab(snippet.id, index)"
            @keydown="handleTabKeydown($event, index)"
          >
            {{ snippet.label }}
          </button>
        </div>
      </div>

      <div class="mcp-tabpanels">
        <div
          v-for="snippet in snippets"
          :key="snippet.id"
          role="tabpanel"
          :id="`mcp-panel-${snippet.id}`"
          :aria-labelledby="`mcp-tab-${snippet.id}`"
          :hidden="activeTabId === snippet.id ? null : 'until-found'"
          @beforematch="activeTabId = snippet.id"
        >
          <div class="mcp-snippet-box">
            <div class="mcp-snippet-head">
              <p class="mcp-snippet-hint">{{ snippet.hint }}</p>
              <span class="mcp-copy-wrap">
                <button
                  type="button"
                  class="btn mcp-copy-btn mcp-copy-btn--subtle"
                  :data-copied="copyStates[snippet.id] === 'copied' ? '' : null"
                  :data-failed="copyStates[snippet.id] === 'failed' ? '' : null"
                  @click="copyPayload(snippet.id, snippet.code, snippet.label)"
                >
                  <svg
                    v-if="copyStates[snippet.id] === 'copied'"
                    class="mcp-copy-icon"
                    viewBox="0 0 16 16"
                    fill="none"
                    aria-hidden="true"
                  >
                    <path
                      d="M3.2 8.5 6.4 11.6 12.8 4.8"
                      stroke="currentColor"
                      stroke-width="1.8"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    />
                  </svg>
                  <svg
                    v-else
                    class="mcp-copy-icon"
                    viewBox="0 0 16 16"
                    fill="none"
                    aria-hidden="true"
                  >
                    <rect
                      x="5.5"
                      y="5.5"
                      width="8"
                      height="8"
                      rx="1.6"
                      stroke="currentColor"
                      stroke-width="1.4"
                    />
                    <path
                      d="M3.5 10.5H3a1.5 1.5 0 0 1-1.5-1.5V3A1.5 1.5 0 0 1 3 1.5h6A1.5 1.5 0 0 1 10.5 3v.5"
                      stroke="currentColor"
                      stroke-width="1.4"
                      stroke-linecap="round"
                    />
                  </svg>
                  <span>{{ copyButtonLabel(snippet.id, snippet.copyLabel) }}</span>
                </button>
                <span
                  class="mcp-copy-status"
                  :class="{ 'is-visible': Boolean(copyAnnouncements[snippet.id]) }"
                  role="status"
                >
                  {{ copyAnnouncements[snippet.id] }}
                </span>
              </span>
            </div>

            <pre class="mcp-code-block" tabindex="0"><code>{{ snippet.code }}</code></pre>
          </div>
        </div>
      </div>
    </div>

    <div class="mcp-card mcp-tools-strip">
      <div class="mcp-tools-strip-head">
        <strong>快速复制工具名</strong>
        <span class="meta">点击任意工具名即可复制到剪贴板，完整参数与说明见下方文档。</span>
      </div>
      <div class="mcp-tool-chips">
        <button
          v-for="tool in toolCatalog"
          :key="tool.name"
          type="button"
          class="mcp-tool-chip"
          :data-copied="copyStates[`tool:${tool.name}`] === 'copied' ? '' : null"
          title="复制工具名"
          @click="copyPayload(`tool:${tool.name}`, tool.name, `工具名 ${tool.name}`)"
        >
          <span class="sr-only">复制工具名</span>
          <code class="mcp-tool-chip-name">{{ tool.name }}</code>
          <span class="mcp-tool-chip-summary">
            {{ copyStates[`tool:${tool.name}`] === "copied" ? "已复制" : tool.summary }}
          </span>
        </button>
      </div>
      <span class="sr-only" role="status">{{ toolStripAnnouncement }}</span>
    </div>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, reactive, ref } from "vue";

import {
  MCP_TOOL_CATALOG,
  buildMcpClientSnippets,
  resolveMcpEndpointUrl,
} from "../data/mcpDocs";
import { useUiStore } from "../stores/ui";

const ui = useUiStore();

const toolCatalog = MCP_TOOL_CATALOG;
const activeTabId = ref("generic");
const tablistRef = ref(null);
const tabButtonRefs = ref([]);

const copyStates = reactive({});
const copyAnnouncements = reactive({});
const toolStripAnnouncement = ref("");
const resetTimers = new Map();
let lastAnnouncement = "";

const endpointUrl = computed(() => {
  const origin =
    typeof window !== "undefined" && window.location ? window.location.origin : "";
  return resolveMcpEndpointUrl(origin);
});

const snippets = computed(() => buildMcpClientSnippets(endpointUrl.value));

function legacyCopyText(text) {
  if (typeof document === "undefined") return false;
  const previousFocus = document.activeElement;
  const field = Object.assign(document.createElement("textarea"), {
    value: text,
  });
  field.setAttribute("readonly", "");
  field.style.cssText =
    "position:fixed;inset-block-start:0;opacity:0;pointer-events:none;";
  document.body.append(field);
  field.select();
  try {
    return document.execCommand("copy");
  } finally {
    field.remove();
    if (previousFocus && typeof previousFocus.focus === "function") {
      previousFocus.focus({ preventScroll: true });
    }
  }
}

async function writeToClipboard(text) {
  const value = String(text || "");
  if (!value) {
    throw new Error("empty");
  }
  try {
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(value);
      return;
    }
    throw new Error("clipboard_unavailable");
  } catch {
    if (!legacyCopyText(value)) {
      throw new Error("copy_failed");
    }
  }
}

function makeUniqueAnnouncement(baseText) {
  let message = baseText;
  if (message === lastAnnouncement) {
    message += "\u00A0";
  }
  lastAnnouncement = message;
  return message;
}

function setCopyFeedback(key, ok, label) {
  const existingTimer = resetTimers.get(key);
  if (existingTimer) {
    window.clearTimeout(existingTimer);
    resetTimers.delete(key);
  }

  copyStates[key] = ok ? "copied" : "failed";
  const statusText = makeUniqueAnnouncement(ok ? "已复制" : "复制失败");

  if (key.startsWith("tool:")) {
    toolStripAnnouncement.value = makeUniqueAnnouncement(
      ok ? `已复制 ${label}` : `复制 ${label} 失败`,
    );
  } else {
    copyAnnouncements[key] = statusText;
  }

  if (ok) {
    ui.success(`已复制${label}`);
  } else {
    ui.error(`复制${label}失败，请手动选中复制`);
  }

  const timer = window.setTimeout(() => {
    delete copyStates[key];
    if (key.startsWith("tool:")) {
      toolStripAnnouncement.value = "";
    } else {
      copyAnnouncements[key] = "";
    }
    resetTimers.delete(key);
  }, 2000);
  resetTimers.set(key, timer);
}

async function copyPayload(key, text, label) {
  try {
    await writeToClipboard(text);
    setCopyFeedback(key, true, label);
  } catch {
    setCopyFeedback(key, false, label);
  }
}

function copyButtonLabel(key, defaultLabel) {
  if (copyStates[key] === "copied") return "已复制";
  if (copyStates[key] === "failed") return "复制失败";
  return defaultLabel;
}

function scrollTabIntoView(index) {
  const buttons = tabButtonRefs.value;
  const target = Array.isArray(buttons) ? buttons[index] : null;
  if (target && typeof target.scrollIntoView === "function") {
    target.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
}

function selectTab(tabId, index, { focus = false } = {}) {
  activeTabId.value = tabId;
  scrollTabIntoView(index);
  if (focus) {
    const buttons = tabButtonRefs.value;
    const target = Array.isArray(buttons) ? buttons[index] : null;
    target?.focus();
  }
}

function handleTabKeydown(event, currentIndex) {
  const list = snippets.value;
  if (!list.length) return;
  let nextIndex = null;
  if (event.key === "ArrowRight") {
    nextIndex = (currentIndex + 1) % list.length;
  } else if (event.key === "ArrowLeft") {
    nextIndex = (currentIndex - 1 + list.length) % list.length;
  } else if (event.key === "Home") {
    nextIndex = 0;
  } else if (event.key === "End") {
    nextIndex = list.length - 1;
  }
  if (nextIndex === null) return;
  event.preventDefault();
  selectTab(list[nextIndex].id, nextIndex, { focus: true });
}

onBeforeUnmount(() => {
  for (const timer of resetTimers.values()) {
    window.clearTimeout(timer);
  }
  resetTimers.clear();
});
</script>

<style scoped>
.mcp-panel {
  display: grid;
  gap: 14px;
}

.mcp-card {
  border: 1px solid var(--hairline);
  border-radius: 14px;
  background: color-mix(in srgb, var(--surface-strong) 94%, var(--accent-soft) 6%);
  padding: 16px;
  display: grid;
  gap: 12px;
}

.mcp-card-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
}

.mcp-card-heading {
  display: grid;
  gap: 3px;
}

.mcp-kicker {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--accent);
}

.mcp-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--text-strong);
}

.mcp-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.mcp-badge {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid color-mix(in srgb, var(--accent) 22%, var(--hairline));
  background: var(--pill-bg);
  color: var(--pill-text);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
}

.mcp-endpoint-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid var(--content-code-border);
  background: var(--content-code-bg);
  color: var(--content-code-text);
}

.mcp-endpoint-url {
  flex: 1 1 auto;
  min-inline-size: 0;
  overflow-wrap: anywhere;
  white-space: normal;
  font-family: var(--font-mono);
  font-size: 14px;
  font-weight: 500;
  color: var(--content-code-text);
  background: transparent;
  padding: 2px 0;
}

.mcp-copy-wrap {
  position: relative;
  display: inline-flex;
  align-items: center;
  flex: none;
}

.mcp-copy-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-inline-size: 36px;
  min-block-size: 36px;
  padding: 6px 14px;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}

.mcp-copy-btn--subtle {
  min-block-size: 32px;
  padding: 5px 12px;
  font-size: 12.5px;
}

.mcp-copy-btn[data-copied] {
  border-color: color-mix(in srgb, var(--success) 55%, transparent);
  background: var(--success);
  color: #ffffff;
}

.mcp-copy-btn[data-failed] {
  border-color: color-mix(in srgb, var(--danger) 55%, transparent);
  background: var(--danger);
  color: #ffffff;
}

.mcp-copy-icon {
  inline-size: 15px;
  block-size: 15px;
  flex: none;
}

.mcp-copy-status {
  position: absolute;
  inset-block-end: calc(100% + 6px);
  inset-inline-end: 0;
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--content-code-bg);
  border: 1px solid var(--content-code-border);
  color: var(--content-code-text);
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
  pointer-events: none;
  opacity: 0;
  transition: opacity 0.16s ease;
}

.mcp-copy-status.is-visible {
  opacity: 1;
}

.mcp-tabs-header {
  border-block-end: 1px solid var(--hairline);
}

.mcp-tablist {
  display: flex;
  gap: 4px;
  overflow-x: auto;
  scroll-snap-type: inline proximity;
  scrollbar-width: none;
}

.mcp-tablist::-webkit-scrollbar {
  display: none;
}

.mcp-tab {
  position: relative;
  flex: none;
  scroll-snap-align: start;
  min-inline-size: 44px;
  min-block-size: 38px;
  padding: 8px 14px;
  border: 0;
  background: transparent;
  color: var(--text-soft);
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: color 0.16s ease;
}

.mcp-tab:hover {
  color: var(--text-strong);
}

.mcp-tab[aria-selected="true"] {
  color: var(--accent);
}

.mcp-tab[aria-selected="true"]::after {
  content: "";
  position: absolute;
  inset: auto 8px 0;
  border-block-end: 3px solid var(--accent);
  border-radius: 3px 3px 0 0;
}

.mcp-panel, .mcp-card, .mcp-tabpanels, .mcp-snippet-box, .mcp-tabs-header,
.mcp-tabpanels > [role="tabpanel"] {
  grid-template-columns: minmax(0, 1fr);
  min-width: 0;
}

/* Keep find-in-page support without overlaying the active copy button. */
.mcp-tabpanels > [hidden] {
  block-size: 0;
  overflow: clip;
  pointer-events: none;
}

.mcp-tab, .mcp-copy-btn {
  scroll-margin-top: calc(var(--topbar-height, 72px) + 10px);
}

.mcp-snippet-box {
  display: grid;
  gap: 10px;
}

.mcp-snippet-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.mcp-snippet-hint {
  margin: 0;
  font-size: 13px;
  color: var(--text-soft);
}

.mcp-code-block {
  margin: 0;
  padding: 14px 16px;
  border-radius: 12px;
  border: 1px solid var(--content-code-border);
  background: var(--content-code-bg);
  color: var(--content-code-text);
  font-family: var(--font-mono);
  font-size: 13px;
  line-height: 1.65;
  overflow-x: auto;
}

.mcp-code-block code {
  font-family: inherit;
  color: inherit;
  background: transparent;
  padding: 0;
}

.mcp-tools-strip-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.mcp-tools-strip-head strong {
  font-size: 14px;
  color: var(--text-strong);
}

.mcp-tool-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.mcp-tool-chip {
  display: inline-flex;
  align-items: center;
  max-width: 100%;
  min-width: 0;
  text-align: start;
  overflow-wrap: anywhere;
  gap: 7px;
  min-block-size: 32px;
  padding: 5px 10px;
  border-radius: 10px;
  border: 1px solid var(--hairline-strong);
  background: var(--surface);
  color: var(--text);
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    transform 0.16s ease;
}

.mcp-tool-chip:hover {
  border-color: color-mix(in srgb, var(--accent) 40%, transparent);
  background: color-mix(in srgb, var(--accent-soft) 50%, var(--surface));
  transform: translateY(-1px);
}

.mcp-tool-chip[data-copied] {
  border-color: color-mix(in srgb, var(--success) 60%, transparent);
  background: color-mix(in srgb, var(--success) 16%, var(--surface));
}

.mcp-tool-chip-name {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  color: var(--accent);
  background: transparent;
  min-width: 0;
  white-space: normal;
  overflow-wrap: anywhere;
  padding: 0;
}

.mcp-tool-chip[data-copied] .mcp-tool-chip-name {
  color: var(--success);
}

.mcp-tool-chip-summary {
  font-size: 12px;
  color: var(--text-soft);
}

.sr-only {
  position: absolute;
  inline-size: 1px;
  block-size: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
  border: 0;
}

@media (max-width: 720px) {
  .mcp-tablist { flex-wrap: wrap; }
  .mcp-tab { padding-inline: 9px; }

  .mcp-tool-chip {
    flex-wrap: wrap;
    row-gap: 4px;
  }

  .mcp-endpoint-bar {
    flex-direction: column;
    align-items: stretch;
  }

  .mcp-endpoint-bar .mcp-copy-wrap,
  .mcp-endpoint-bar .mcp-copy-btn {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .mcp-copy-status,
  .mcp-tab,
  .mcp-tool-chip {
    transition: opacity 0.12s linear;
  }

  .mcp-tool-chip:hover {
    transform: none;
  }
}
</style>
