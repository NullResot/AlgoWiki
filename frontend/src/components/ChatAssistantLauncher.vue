<template>
  <div v-if="config.enabled" class="assistant-root">
    <Transition name="assistant-teaser">
      <UButton variant="ghost" color="neutral"
        v-if="showTeaser && !isOpen"
        type="button"
        class="assistant-teaser"
        :class="teaserClassName"
        :style="teaserStyle"
        @click="handleTeaserClick"
      >
        <span>{{ teaserText }}</span>
      </UButton>
    </Transition>

    <Transition name="assistant-panel">
      <section
        v-if="isOpen"
        class="assistant-panel"
        :class="{ 'is-resizing': resizeState.active }"
        :style="panelStyle"
        role="dialog"
        aria-label="AlgoWiki 助手"
        @pointerdown.stop
      >
        <header class="assistant-header">
          <div class="assistant-header-copy">
            <div class="assistant-avatar" aria-hidden="true">
              <img :src="assistantPortraitUrl" alt="" draggable="false" />
            </div>
            <div>
              <p class="assistant-kicker">Site Assistant</p>
              <h3>{{ config.assistant_name }}</h3>
            </div>
          </div>

          <div class="assistant-header-actions">
            <UButton variant="ghost" color="neutral"
              v-if="hasConversationMessages && !loading"
              type="button"
              class="assistant-clear"
              aria-label="清空对话"
              title="清空当前对话"
              @click="clearConversation"
            >
              清空
            </UButton>
            <UButton variant="ghost" color="neutral" type="button" class="assistant-close" aria-label="关闭助手" @click="closePanel">
              <svg viewBox="0 0 20 20" focusable="false" aria-hidden="true">
                <path
                  d="M5.3 5.3a1 1 0 011.4 0L10 8.6l3.3-3.3a1 1 0 111.4 1.4L11.4 10l3.3 3.3a1 1 0 01-1.4 1.4L10 11.4l-3.3 3.3a1 1 0 01-1.4-1.4L8.6 10 5.3 6.7a1 1 0 010-1.4z"
                  fill="currentColor"
                />
              </svg>
            </UButton>
          </div>
        </header>

        <div class="assistant-info">
          <svg viewBox="0 0 20 20" focusable="false" aria-hidden="true">
            <path
              d="M10 1.7a8.3 8.3 0 110 16.6 8.3 8.3 0 010-16.6zm0 1.8a6.5 6.5 0 100 13 6.5 6.5 0 000-13zm0 8a.9.9 0 01.9.9v2.2a.9.9 0 11-1.8 0v-2.2a.9.9 0 01.9-.9zm0-4.5a1.1 1.1 0 110 2.2 1.1 1.1 0 010-2.2z"
              fill="currentColor"
            />
          </svg>
          <span>仅基于站内公开内容回答，并附上对应来源。</span>
        </div>

        <div ref="messageListRef" class="assistant-body">
          <article
            v-for="item in messages"
            :key="item.id"
            class="assistant-message"
            :class="`assistant-message--${item.role}`"
          >
            <div class="assistant-bubble">
              <section v-if="item.role === 'assistant'" class="markdown" v-html="renderMarkdown(item.content)"></section>
              <p v-else>{{ item.content }}</p>

              <div v-if="getCompactSources(item).length" class="assistant-sources">
                <strong>对应来源</strong>
                <a
                  v-for="source in getCompactSources(item)"
                  :key="`${item.id}-${source.url}-${source.title}`"
                  class="assistant-source"
                  :href="sanitizeHref(source.url, { allowRelative: true }) || undefined"
                  :target="isInternalSourceUrl(source.url) ? undefined : '_blank'"
                  rel="noopener noreferrer"
                  :title="source.title"
                  @click="handleSourceClick(source, $event)"
                >
                  <span>{{ source.title }}</span>
                </a>
                <span v-if="getOverflowSourceCount(item) > 0" class="assistant-source assistant-source--overflow">
                  +{{ getOverflowSourceCount(item) }}
                </span>
              </div>
            </div>
          </article>

          <article v-if="loading" class="assistant-message assistant-message--assistant">
            <div class="assistant-bubble assistant-bubble--loading">
              <span></span>
              <span></span>
              <span></span>
            </div>
          </article>
        </div>

        <div v-if="showSuggestions" class="assistant-suggestions">
          <UButton variant="ghost" color="neutral"
            v-for="question in config.suggested_questions"
            :key="question"
            type="button"
            class="assistant-suggestion"
            @click="sendSuggested(question)"
          >
            {{ question }}
          </UButton>
        </div>

        <form class="assistant-footer" @submit.prevent="submitMessage()">
          <div class="assistant-composer">
            <UTextarea variant="none"
              ref="inputRef"
              v-model="draft"
              class="field-shell" :ui="{ base: 'assistant-input' }"
              :rows="1"
              maxlength="1500"
              placeholder="输入你想了解的内容..."
              @input="handleComposerInput"
              @keydown="handleComposerKeydown" />

            <UButton variant="ghost" color="neutral"
              type="submit"
              class="assistant-send"
              :class="{ 'assistant-send--enabled': draft.trim() && !loading }"
              :disabled="loading || !draft.trim()"
              aria-label="发送消息"
            >
              <svg viewBox="0 0 20 20" focusable="false" aria-hidden="true">
                <path
                  d="M10 4.4a1 1 0 011 1v6.2l2.4-2.4a1 1 0 111.4 1.4l-4.1 4.1a1 1 0 01-1.4 0l-4.1-4.1a1 1 0 111.4-1.4L9 11.6V5.4a1 1 0 011-1z"
                  fill="currentColor"
                />
              </svg>
            </UButton>
          </div>

          <p class="assistant-meta">{{ helperText }}</p>
        </form>

        <UButton variant="ghost" color="neutral"
          v-if="!isMobile"
          type="button"
          class="assistant-resize-handle"
          aria-label="调整对话框大小"
          @pointerdown.stop.prevent="startResize"
        >
          <span></span>
          <span></span>
          <span></span>
        </UButton>
      </section>
    </Transition>

    <div
      class="assistant-launcher-wrap"
      :class="{ 'is-dragging': dragState.active }"
      :style="launcherStyle"
    >
      <UButton variant="ghost" color="neutral"
        type="button"
        class="assistant-launcher"
        :aria-expanded="isOpen"
        aria-label="打开 AlgoWiki 助手"
        @pointerdown="startDrag"
        @click="handleLauncherClick"
        @dragstart.prevent
      >
        <span class="assistant-launcher-icon" aria-hidden="true">
          <img :src="assistantPortraitUrl" alt="" draggable="false" />
        </span>
      </UButton>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { captchaErrorMessage, getCaptchaProof, isCaptchaCanceled } from "../composables/useCaptcha";
import api from "../services/api";
import { renderMarkdown } from "../services/markdown";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { sanitizeHref, sanitizeInternalPath } from "../utils/url";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const ui = useUiStore();
const assistantPortraitUrl = "/assistant-junior-sister.jpg";

const LAUNCHER_WIDTH = 60;
const LAUNCHER_HEIGHT = 60;
const DESKTOP_PANEL_WIDTH = 380;
const DESKTOP_PANEL_HEIGHT = 720;
const DESKTOP_PANEL_LAUNCHER_GAP = 10;
const MIN_PANEL_WIDTH = 320;
const MIN_PANEL_HEIGHT = 420;
const VIEWPORT_MARGIN = 16;
const TEASER_WIDTH = 280;
const TEASER_APPROX_HEIGHT = 76;
const TEASER_SHOW_DURATION_MS = 8000;
const TEASER_INITIAL_DELAY_MS = 1200;
const TEASER_REPEAT_INTERVAL_MS = 6 * 60 * 60 * 1000;
const STORAGE_KEYS = {
  session: "algowiki_assistant_session_id_v1",
  position: "algowiki_assistant_position_v1",
  size: "algowiki_assistant_panel_size_v1",
  teaserLastShown: "algowiki_assistant_teaser_last_shown_v1",
};

const config = reactive({
  enabled: false,
  assistant_name: "",
  welcome_message: "",
  teaser_message: "",
  suggested_questions: [],
});

const viewport = reactive({
  width: typeof window === "undefined" ? 1280 : window.innerWidth,
  height: typeof window === "undefined" ? 720 : window.innerHeight,
});

const position = reactive(loadLauncherPosition());
const panelSize = reactive(loadPanelSize());
const dragState = reactive({
  active: false,
  pointerId: null,
  originX: 0,
  originY: 0,
  offsetX: 0,
  offsetY: 0,
  moved: false,
});
const resizeState = reactive({
  active: false,
  originX: 0,
  originY: 0,
  startWidth: DESKTOP_PANEL_WIDTH,
  startHeight: DESKTOP_PANEL_HEIGHT,
});

const messages = ref([]);
const draft = ref("");
const loading = ref(false);
const isOpen = ref(false);
const showTeaser = ref(false);
const suppressNextClick = ref(false);
const inputRef = ref(null);
const messageListRef = ref(null);
const sessionId = ref("");
const teaserText = computed(
  () =>
    String(config.teaser_message || "").trim() ||
    "杂鱼师兄，想要更方便地了解AlgoWiki，可以点击询问小小丛雨我哦~"
);
let messageSeed = 1;
let teaserDelayTimer = null;
let teaserHideTimer = null;
let teaserPollTimer = null;

const launcherStyle = computed(() => ({
  transform: `translate3d(${position.x}px, ${position.y}px, 0)`,
}));

const isMobile = computed(() => viewport.width <= 640);
const panelStyle = computed(() => {
  if (isMobile.value) {
    return {};
  }

  const width = clamp(panelSize.width, MIN_PANEL_WIDTH, Math.max(MIN_PANEL_WIDTH, viewport.width - VIEWPORT_MARGIN * 2));
  const height = clamp(
    panelSize.height,
    MIN_PANEL_HEIGHT,
    Math.max(MIN_PANEL_HEIGHT, viewport.height - 40)
  );
  const left = clamp(
    position.x + LAUNCHER_WIDTH - width + 8,
    VIEWPORT_MARGIN,
    viewport.width - width - VIEWPORT_MARGIN
  );
  const bottom = clamp(
    viewport.height - position.y + DESKTOP_PANEL_LAUNCHER_GAP,
    VIEWPORT_MARGIN,
    viewport.height - height - 24
  );

  return {
    width: `${width}px`,
    height: `${height}px`,
    left: `${left}px`,
    bottom: `${bottom}px`,
  };
});

const hasConversationMessages = computed(() =>
  messages.value.some((item) => item.role === "user" || !item.isWelcome)
);

const showSuggestions = computed(
  () =>
    !loading.value &&
    messages.value.filter((item) => item.role === "user" || !item.isWelcome).length <= 1 &&
    config.suggested_questions.length > 0
);

const teaserPlacement = computed(() => ({
  horizontal: position.x > viewport.width / 2 ? "left" : "right",
  vertical: position.y > viewport.height / 2 ? "top" : "bottom",
}));

const teaserClassName = computed(
  () => `assistant-teaser--${teaserPlacement.value.horizontal} assistant-teaser--${teaserPlacement.value.vertical}`
);

const teaserStyle = computed(() => {
  const width = Math.min(TEASER_WIDTH, Math.max(220, viewport.width - VIEWPORT_MARGIN * 2));
  const bubbleLeft =
    teaserPlacement.value.horizontal === "left"
      ? position.x - width - 14
      : position.x + LAUNCHER_WIDTH + 14;
  const bubbleTop =
    teaserPlacement.value.vertical === "top"
      ? position.y - TEASER_APPROX_HEIGHT - 16
      : position.y + LAUNCHER_HEIGHT + 16;

  return {
    width: `${width}px`,
    left: `${clamp(bubbleLeft, VIEWPORT_MARGIN, viewport.width - width - VIEWPORT_MARGIN)}px`,
    top: `${clamp(bubbleTop, 24, viewport.height - TEASER_APPROX_HEIGHT - 24)}px`,
  };
});

const helperText = computed(() => {
  const remaining = 1500 - String(draft.value || "").length;
  return `仅回答站内公开内容 · 剩余 ${remaining} 字`;
});

function clamp(value, min, max) {
  if (max < min) return min;
  return Math.min(Math.max(value, min), max);
}

function loadLauncherPosition() {
  const fallback = {
    x: typeof window === "undefined" ? 24 : Math.max(VIEWPORT_MARGIN, window.innerWidth - LAUNCHER_WIDTH - 28),
    y: typeof window === "undefined" ? 420 : Math.max(88, window.innerHeight - LAUNCHER_HEIGHT - 44),
  };

  if (typeof window === "undefined") {
    return fallback;
  }

  try {
    const raw = window.localStorage.getItem(STORAGE_KEYS.position);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw);
    return {
      x: Number.isFinite(parsed?.x) ? parsed.x : fallback.x,
      y: Number.isFinite(parsed?.y) ? parsed.y : fallback.y,
    };
  } catch {
    return fallback;
  }
}

function loadPanelSize() {
  const fallback = {
    width: DESKTOP_PANEL_WIDTH,
    height:
      typeof window === "undefined"
        ? DESKTOP_PANEL_HEIGHT
        : Math.min(DESKTOP_PANEL_HEIGHT, Math.max(MIN_PANEL_HEIGHT, window.innerHeight - 40)),
  };

  if (typeof window === "undefined") {
    return fallback;
  }

  try {
    const raw = window.localStorage.getItem(STORAGE_KEYS.size);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw);
    return {
      width: Number.isFinite(parsed?.width) ? parsed.width : fallback.width,
      height: Number.isFinite(parsed?.height) ? parsed.height : fallback.height,
    };
  } catch {
    return fallback;
  }
}

function persistLauncherPosition() {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEYS.position, JSON.stringify({ x: position.x, y: position.y }));
}

function persistPanelSize() {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEYS.size, JSON.stringify({ width: panelSize.width, height: panelSize.height }));
}

function getTeaserLastShownAt() {
  if (typeof window === "undefined") return 0;
  const raw = Number(window.localStorage.getItem(STORAGE_KEYS.teaserLastShown) || 0);
  return Number.isFinite(raw) ? raw : 0;
}

function persistTeaserLastShown(value = Date.now()) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEYS.teaserLastShown, String(value));
}

function clearTeaserTimers() {
  if (teaserDelayTimer) {
    window.clearTimeout(teaserDelayTimer);
    teaserDelayTimer = null;
  }
  if (teaserHideTimer) {
    window.clearTimeout(teaserHideTimer);
    teaserHideTimer = null;
  }
  if (teaserPollTimer) {
    window.clearInterval(teaserPollTimer);
    teaserPollTimer = null;
  }
}

function shouldShowTeaserNow() {
  if (!config.enabled || isOpen.value || !teaserText.value) return false;
  const lastShownAt = getTeaserLastShownAt();
  return !lastShownAt || Date.now() - lastShownAt >= TEASER_REPEAT_INTERVAL_MS;
}

function hideTeaser() {
  showTeaser.value = false;
  if (teaserHideTimer) {
    window.clearTimeout(teaserHideTimer);
    teaserHideTimer = null;
  }
}

function showTeaserNow() {
  if (!shouldShowTeaserNow()) return;
  showTeaser.value = true;
  persistTeaserLastShown();
  if (teaserHideTimer) {
    window.clearTimeout(teaserHideTimer);
  }
  teaserHideTimer = window.setTimeout(() => {
    hideTeaser();
  }, TEASER_SHOW_DURATION_MS);
}

function queueTeaser(delay = TEASER_INITIAL_DELAY_MS) {
  if (typeof window === "undefined") return;
  if (teaserDelayTimer) {
    window.clearTimeout(teaserDelayTimer);
    teaserDelayTimer = null;
  }
  if (!shouldShowTeaserNow()) return;
  teaserDelayTimer = window.setTimeout(() => {
    teaserDelayTimer = null;
    showTeaserNow();
  }, delay);
}

function getOrCreateSessionId() {
  if (typeof window === "undefined") {
    return "assistant-session-server";
  }

  const existing = window.localStorage.getItem(STORAGE_KEYS.session);
  if (existing) return existing;

  const generated =
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `assistant-${Date.now()}-${Math.random().toString(16).slice(2)}`;
  window.localStorage.setItem(STORAGE_KEYS.session, generated);
  return generated;
}

function seedWelcomeMessage() {
  messages.value = config.enabled
    ? [
        {
          id: messageSeed++,
          role: "assistant",
          content: config.welcome_message,
          sources: [],
          isWelcome: true,
        },
      ]
    : [];
}

function normalizeErrorText(error, fallback = "助手暂时不可用，请稍后再试。") {
  const payload = error?.response?.data;
  if (payload?.code && String(payload.code).startsWith("CAPTCHA_")) {
    return captchaErrorMessage(error, fallback);
  }
  if (!payload) return String(error?.message || "").trim() || fallback;
  if (typeof payload === "string") return payload;
  if (typeof payload.detail === "string") return payload.detail;
  if (typeof payload.message === "string") return payload.message;
  return fallback;
}

function buildHistoryPayload() {
  return messages.value
    .filter((item) => item.role === "user" || (item.role === "assistant" && !item.isWelcome))
    .slice(-8)
    .map((item) => ({
      role: item.role,
      content: item.content,
    }));
}

function getCurrentPageTitle() {
  if (typeof document === "undefined") return "";
  const selectors = [
    "main .article-header h1",
    "main .qa-header h1",
    "main .zone-header h1",
    "main .extra-head .section-title",
    "main h1",
    "main .section-title",
  ];
  for (const selector of selectors) {
    const text = String(document.querySelector(selector)?.textContent || "")
      .replace(/\s+/g, " ")
      .trim();
    if (text) return text;
  }
  return String(document.title || "")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 120);
}

function buildPageContextPayload() {
  const rawPath = String(route.path || route.fullPath || "").trim();
  const currentPath = rawPath.split(/[?#]/, 1)[0].trim().slice(0, 255);
  const isSensitiveRoute =
    currentPath.startsWith("/manage") || currentPath.startsWith("/review");
  const currentTitle = isSensitiveRoute ? "" : getCurrentPageTitle().slice(0, 120);
  return {
    current_path: currentPath,
    current_title: currentTitle,
  };
}

function normalizeSourceTitle(source) {
  return String(source?.title || "")
    .replace(/\s+/g, " ")
    .trim();
}

function getUniqueSources(item) {
  const unique = [];
  const seen = new Set();
  for (const source of Array.isArray(item?.sources) ? item.sources : []) {
    const title = normalizeSourceTitle(source);
    const url = sanitizeHref(source?.url, { allowRelative: true });
    if (!title || !url) continue;
    const key = `${url}::${title}`;
    if (seen.has(key)) continue;
    seen.add(key);
    unique.push({
      ...source,
      title,
      url,
    });
  }
  return unique;
}

function getCompactSources(item) {
  return getUniqueSources(item).slice(0, 3);
}

function getOverflowSourceCount(item) {
  return Math.max(0, getUniqueSources(item).length - 3);
}

function isInternalSourceUrl(value) {
  return Boolean(sanitizeInternalPath(value));
}

async function handleSourceClick(source, event) {
  const url = sanitizeHref(source?.url, { allowRelative: true });
  if (!url) {
    event.preventDefault();
    return;
  }
  if (!isInternalSourceUrl(url)) return;
  event.preventDefault();
  closePanel();
  await router.push(url);
  if (url.includes("#")) {
    window.setTimeout(() => {
      const hash = url.split("#", 2)[1] || "";
      const anchorId = decodeURIComponent(hash.split("?", 1)[0] || "");
      if (!anchorId) return;
      const target =
        document.getElementById(anchorId) ||
        document.getElementById(`user-content-heading-${anchorId.replace(/^heading-/, "")}`) ||
        document.getElementById(`user-content-${anchorId}`);
      target?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 120);
  }
}

function clampPanelSize() {
  panelSize.width = clamp(
    panelSize.width,
    MIN_PANEL_WIDTH,
    Math.max(MIN_PANEL_WIDTH, viewport.width - VIEWPORT_MARGIN * 2)
  );
  panelSize.height = clamp(
    panelSize.height,
    MIN_PANEL_HEIGHT,
    Math.max(MIN_PANEL_HEIGHT, viewport.height - 40)
  );
}

function adjustComposerHeight() {
  const node = inputRef.value?.textareaRef;
  if (!node) return;
  node.style.height = "auto";
  node.style.height = `${Math.min(node.scrollHeight, 120)}px`;
}

async function loadAssistantConfig() {
  try {
    const { data } = await api.get("/assistant/config/");
    config.enabled = Boolean(data?.enabled);
    config.assistant_name = String(data?.assistant_name || "").trim() || "AlgoWiki 助手";
    config.welcome_message = String(data?.welcome_message || "").trim();
    config.teaser_message = String(data?.teaser_message || "").trim();
    config.suggested_questions = Array.isArray(data?.suggested_questions) ? data.suggested_questions : [];
    if (config.enabled) {
      seedWelcomeMessage();
    } else {
      messages.value = [];
    }
  } catch {
    config.enabled = false;
    messages.value = [];
  }
}

async function scrollToBottom() {
  await nextTick();
  const node = messageListRef.value;
  if (node) {
    node.scrollTop = node.scrollHeight;
  }
}

async function focusInput() {
  await nextTick();
  adjustComposerHeight();
  inputRef.value?.textareaRef?.focus?.();
}

async function openPanel() {
  hideTeaser();
  isOpen.value = true;
  await focusInput();
  await scrollToBottom();
}

function closePanel() {
  isOpen.value = false;
}

async function clearConversation() {
  if (!hasConversationMessages.value || loading.value) return;
  const confirmed = await ui.confirm({
    title: "清空对话记录？",
    message: "清空后将重新开始当前会话。",
    confirmText: "清空",
    cancelText: "取消",
    tone: "warning",
  });
  if (!confirmed) return;
  seedWelcomeMessage();
  await focusInput();
}

async function handleTeaserClick() {
  await openPanel();
}

async function handleLauncherClick() {
  if (suppressNextClick.value) {
    suppressNextClick.value = false;
    return;
  }

  if (isOpen.value) {
    closePanel();
    return;
  }
  await openPanel();
}

function stopDrag() {
  if (typeof window === "undefined") return;
  window.removeEventListener("pointermove", handlePointerMove);
  window.removeEventListener("pointerup", handlePointerUp);
  window.removeEventListener("pointercancel", handlePointerUp);
}

function clampLauncherPosition() {
  position.x = clamp(position.x, VIEWPORT_MARGIN, viewport.width - LAUNCHER_WIDTH - VIEWPORT_MARGIN);
  position.y = clamp(position.y, 24, viewport.height - LAUNCHER_HEIGHT - VIEWPORT_MARGIN);
}

function startDrag(event) {
  if (event.button !== undefined && event.button !== 0) return;
  hideTeaser();
  dragState.active = true;
  dragState.pointerId = event.pointerId;
  dragState.originX = event.clientX;
  dragState.originY = event.clientY;
  dragState.offsetX = event.clientX - position.x;
  dragState.offsetY = event.clientY - position.y;
  dragState.moved = false;

  if (typeof window !== "undefined") {
    window.addEventListener("pointermove", handlePointerMove);
    window.addEventListener("pointerup", handlePointerUp);
    window.addEventListener("pointercancel", handlePointerUp);
  }
}

function startResize(event) {
  if (isMobile.value) return;
  if (event.button !== undefined && event.button !== 0) return;
  resizeState.active = true;
  resizeState.originX = event.clientX;
  resizeState.originY = event.clientY;
  resizeState.startWidth = panelSize.width;
  resizeState.startHeight = panelSize.height;

  if (typeof window !== "undefined") {
    window.addEventListener("pointermove", handlePointerMove);
    window.addEventListener("pointerup", handlePointerUp);
    window.addEventListener("pointercancel", handlePointerUp);
  }
}

function handlePointerMove(event) {
  if (resizeState.active) {
    panelSize.width = resizeState.startWidth + (resizeState.originX - event.clientX);
    panelSize.height = resizeState.startHeight + (resizeState.originY - event.clientY);
    clampPanelSize();
    return;
  }

  if (!dragState.active) return;
  const deltaX = Math.abs(event.clientX - dragState.originX);
  const deltaY = Math.abs(event.clientY - dragState.originY);
  if (deltaX > 4 || deltaY > 4) {
    dragState.moved = true;
  }
  position.x = event.clientX - dragState.offsetX;
  position.y = event.clientY - dragState.offsetY;
  clampLauncherPosition();
}

function handlePointerUp() {
  const wasDragging = dragState.active;
  const wasResizing = resizeState.active;
  if (!wasDragging && !wasResizing) return;

  if (wasDragging) {
    suppressNextClick.value = dragState.moved;
    dragState.active = false;
    dragState.pointerId = null;
    clampLauncherPosition();
    persistLauncherPosition();
  }

  if (wasResizing) {
    resizeState.active = false;
    clampPanelSize();
    persistPanelSize();
  }

  stopDrag();
}

function handleComposerInput() {
  adjustComposerHeight();
}

function handleComposerKeydown(event) {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    submitMessage();
  }
}

async function submitMessage(nextMessage = "") {
  const message = String(nextMessage || draft.value || "").trim();
  if (!message || loading.value || !config.enabled) return;

  loading.value = true;
  let captcha = null;
  try {
    captcha = await getCaptchaProof("assistant_chat");
  } catch (error) {
    loading.value = false;
    if (isCaptchaCanceled(error)) {
      ui.info(captchaErrorMessage(error));
      return;
    }
    ui.error(captchaErrorMessage(error, "人机验证未完成，请稍后重试。"));
    return;
  }

  const activeSessionId = sessionId.value || getOrCreateSessionId();
  sessionId.value = activeSessionId;
  const history = buildHistoryPayload();
  messages.value.push({
    id: messageSeed++,
    role: "user",
    content: message,
    sources: [],
    isWelcome: false,
  });
  draft.value = "";
  await nextTick();
  adjustComposerHeight();
  await scrollToBottom();

  try {
    const { data } = await api.post("/assistant/chat/", {
      message,
      history,
      session_id: activeSessionId,
      captcha,
      ...buildPageContextPayload(),
    });
    messages.value.push({
      id: messageSeed++,
      role: "assistant",
      content: String(data?.answer || "").trim() || "当前没有可用回答。",
      sources: Array.isArray(data?.sources) ? data.sources : [],
      isWelcome: false,
    });
    await scrollToBottom();
  } catch (error) {
    const detail = normalizeErrorText(error);
    messages.value.push({
      id: messageSeed++,
      role: "assistant",
      content: detail,
      sources: [],
      isWelcome: false,
    });
    ui.error(detail);
    await scrollToBottom();
  } finally {
    loading.value = false;
    await focusInput();
  }
}

async function sendSuggested(question) {
  if (!question) return;
  await submitMessage(question);
}

function handleResize() {
  if (typeof window === "undefined") return;
  viewport.width = window.innerWidth;
  viewport.height = window.innerHeight;
  clampLauncherPosition();
  clampPanelSize();
  persistLauncherPosition();
  persistPanelSize();
}

function handleKeydown(event) {
  if (event.key === "Escape" && isOpen.value) {
    closePanel();
  }
}

watch(
  () => messages.value.length,
  async () => {
    await scrollToBottom();
  }
);

watch(
  () => isOpen.value,
  async (value) => {
    if (value) {
      hideTeaser();
      await focusInput();
      await scrollToBottom();
      return;
    }
    queueTeaser(900);
  }
);

watch(
  () => draft.value,
  async () => {
    await nextTick();
    adjustComposerHeight();
  }
);

watch(
  () => `${auth.isAuthenticated ? "auth" : "anon"}:${auth.user?.id || ""}`,
  (nextIdentity, prevIdentity) => {
    if (prevIdentity === undefined || nextIdentity === prevIdentity) return;
    sessionId.value = "";
    draft.value = "";
    seedWelcomeMessage();
  }
);

watch(
  () => route.fullPath,
  () => {
    if (isOpen.value) return;
    queueTeaser(900);
  }
);

onMounted(async () => {
  clampLauncherPosition();
  clampPanelSize();
  await loadAssistantConfig();
  if (typeof window !== "undefined") {
    teaserPollTimer = window.setInterval(() => {
      if (!showTeaser.value && !isOpen.value) {
        queueTeaser(0);
      }
    }, 60 * 1000);
  }
  queueTeaser();
  await nextTick();
  adjustComposerHeight();
  if (typeof window !== "undefined") {
    window.addEventListener("resize", handleResize);
    window.addEventListener("keydown", handleKeydown);
  }
});

onBeforeUnmount(() => {
  stopDrag();
  clearTeaserTimers();
  if (typeof window !== "undefined") {
    window.removeEventListener("resize", handleResize);
    window.removeEventListener("keydown", handleKeydown);
  }
});
</script>

<style scoped>
.assistant-root {
  position: fixed;
  inset: 0;
  z-index: 70;
  pointer-events: none;
}

.assistant-panel {
  position: fixed;
  display: grid;
  grid-template-rows: auto auto minmax(0, 1fr) auto auto;
  overflow: hidden;
  border-radius: 1.75rem;
  border: 1px solid var(--ui-border-accented);
  background: var(--ui-bg);
  backdrop-filter: blur(24px) saturate(1.2);
  box-shadow: var(--shadow-md);
  pointer-events: auto;
  transform-origin: bottom right;
  font-size: 14px;
}

.assistant-panel.is-resizing {
  transition: none !important;
  user-select: none;
}

.assistant-teaser {
  position: fixed;
  z-index: 71;
  border: 1px solid var(--ui-border-accented);
  border-radius: 1.15rem;
  padding: 0.82rem 0.95rem;
  background: var(--ui-bg);
  color: var(--ui-text-highlighted);
  font-size: 0.88rem;
  line-height: 1.45;
  text-align: left;
  box-shadow: var(--shadow-md);
  backdrop-filter: blur(18px) saturate(1.12);
  pointer-events: auto;
  cursor: pointer;
  transition:
    transform var(--dur-fast, 150ms) var(--ease-out, ease),
    box-shadow var(--dur-fast, 150ms) var(--ease-standard, ease),
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.assistant-teaser:hover {
  transform: translate3d(0, -1px, 0);
  border-color: var(--ui-primary);
}

.assistant-teaser::after {
  content: "";
  position: absolute;
  width: 0.9rem;
  height: 0.9rem;
  background: var(--ui-bg);
  border-right: 1px solid var(--ui-border-accented);
  border-bottom: 1px solid var(--ui-border-accented);
  transform: rotate(45deg);
}

.assistant-teaser--left.assistant-teaser--top::after {
  right: 1rem;
  bottom: -0.34rem;
}

.assistant-teaser--right.assistant-teaser--top::after {
  left: 1rem;
  bottom: -0.34rem;
}

.assistant-teaser--left.assistant-teaser--bottom::after {
  right: 1rem;
  top: -0.34rem;
  transform: rotate(225deg);
}

.assistant-teaser--right.assistant-teaser--bottom::after {
  left: 1rem;
  top: -0.34rem;
  transform: rotate(225deg);
}

.assistant-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
  padding: 1.05rem 1.2rem 0.75rem;
  border-bottom: 1px solid var(--ui-border);
}

.assistant-header-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.assistant-clear {
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  padding: 5px 10px;
  background: var(--ui-bg-muted);
  color: var(--ui-text-muted);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.assistant-clear:hover {
  color: var(--ui-text-highlighted);
  background: var(--ui-bg);
}

.assistant-clear:active {
  transform: scale(0.95);
}

.assistant-header-copy {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-width: 0;
}

.assistant-avatar {
  width: 2.6rem;
  height: 2.6rem;
  border-radius: 999px;
  overflow: hidden;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--ui-bg-muted);
  box-shadow: var(--shadow-sm);
  flex: 0 0 auto;
}

.assistant-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.assistant-kicker {
  margin: 0 0 0.1rem;
  color: var(--ui-text-muted);
  font-size: 0.62rem;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.assistant-header h3 {
  margin: 0;
  color: var(--ui-text-highlighted);
  font-size: clamp(1.12rem, 1.8vw, 1.34rem);
  line-height: 1.1;
  letter-spacing: -0.025em;
}

.assistant-close {
  width: 2.15rem;
  height: 2.15rem;
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  background: var(--ui-bg-muted);
  color: var(--ui-text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  cursor: pointer;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.assistant-close:hover {
  background: var(--ui-bg);
  color: var(--ui-text-highlighted);
}

.assistant-close:active {
  transform: scale(0.93);
}

.assistant-close svg {
  width: 0.92rem;
  height: 0.92rem;
}

.assistant-info {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.62rem 1.2rem;
  color: var(--ui-text-muted);
  font-size: 0.74rem;
  background: var(--ui-bg-muted);
  border-bottom: 1px solid var(--ui-border);
}

.assistant-info svg {
  width: 0.88rem;
  height: 0.88rem;
  flex: 0 0 auto;
}

.assistant-body {
  min-height: 0;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
  padding: 1.1rem 1.15rem 0.85rem;
  scrollbar-width: thin;
  scrollbar-color: rgba(148, 163, 184, 0.78) transparent;
}

.assistant-body::-webkit-scrollbar {
  width: 8px;
}

.assistant-body::-webkit-scrollbar-track {
  background: transparent;
}

.assistant-body::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.78);
}

.assistant-message {
  display: flex;
  width: 100%;
  min-width: 0;
}

.assistant-message--assistant {
  justify-content: flex-start;
}

.assistant-message--user {
  justify-content: flex-end;
}

.assistant-bubble {
  width: min(100%, 85%);
  max-width: 100%;
  min-width: 0;
  padding: 0.8rem 0.95rem;
  border-radius: 1.22rem;
  background: var(--ui-bg-muted);
  border: 1px solid var(--ui-border);
  color: var(--ui-text-highlighted);
  box-shadow: var(--shadow-sm);
  display: grid;
  gap: 0.72rem;
  word-break: break-word;
  overflow-wrap: anywhere;
  overflow: hidden;
  font-size: 0.9rem;
}

.assistant-message--assistant .assistant-bubble {
  border-top-left-radius: 0.52rem;
}

.assistant-message--user .assistant-bubble {
  background: var(--accent-gradient);
  border-color: transparent;
  color: var(--ui-text-inverted);
  border-top-right-radius: 0.52rem;
}

.assistant-bubble :deep(p),
.assistant-bubble :deep(ol),
.assistant-bubble :deep(ul),
.assistant-bubble :deep(pre),
.assistant-bubble :deep(blockquote) {
  margin: 0;
}

.assistant-bubble :deep(p),
.assistant-bubble :deep(li),
.assistant-bubble :deep(blockquote),
.assistant-bubble :deep(td),
.assistant-bubble :deep(th) {
  line-height: 1.48;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.assistant-bubble :deep(h1),
.assistant-bubble :deep(h2),
.assistant-bubble :deep(h3),
.assistant-bubble :deep(h4) {
  margin: 0;
  line-height: 1.28;
}

.assistant-bubble :deep(h1) {
  font-size: 1.02rem;
}

.assistant-bubble :deep(h2) {
  font-size: 0.96rem;
}

.assistant-bubble :deep(h3),
.assistant-bubble :deep(h4) {
  font-size: 0.91rem;
}

.assistant-bubble :deep(ol),
.assistant-bubble :deep(ul) {
  padding-left: 1.15rem;
}

.assistant-bubble :deep(.markdown) {
  min-width: 0;
  max-width: 100%;
  overflow-wrap: anywhere;
}

.assistant-bubble :deep(a) {
  overflow-wrap: anywhere;
  word-break: break-word;
}

.assistant-bubble :deep(table),
.assistant-bubble :deep(pre),
.assistant-bubble :deep(.katex-display),
.assistant-bubble :deep(img) {
  max-width: 100%;
}

.assistant-bubble :deep(table) {
  display: block;
  overflow-x: auto;
}

.assistant-bubble :deep(pre) {
  min-width: 0;
}

.assistant-bubble :deep(:not(pre) > code) {
  white-space: break-spaces;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.assistant-message--user .assistant-bubble :deep(a) {
  color: inherit;
}

.assistant-bubble--loading {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  width: auto;
  min-width: 4.8rem;
}

.assistant-bubble--loading span {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 999px;
  background: var(--ui-primary);
  opacity: 0.32;
  animation: assistant-pulse 1s infinite ease-in-out;
}

.assistant-bubble--loading span:nth-child(2) {
  animation-delay: 0.16s;
}

.assistant-bubble--loading span:nth-child(3) {
  animation-delay: 0.32s;
}

.assistant-sources {
  display: flex;
  flex-wrap: wrap;
  gap: 0.38rem;
  align-items: center;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  padding-top: 0.58rem;
  border-top: 1px solid var(--ui-border);
}

.assistant-sources strong {
  display: none;
}

.assistant-message--user .assistant-sources strong {
  display: none;
}

.assistant-source {
  display: inline-flex;
  align-items: center;
  flex: 0 1 auto;
  max-width: 100%;
  min-width: 0;
  min-height: 1.78rem;
  padding: 0.24rem 0.6rem;
  border-radius: 999px;
  text-decoration: none;
  color: inherit;
  background: var(--ui-bg);
  border: 1px solid var(--ui-border);
  transition:
    transform var(--dur-fast, 150ms) var(--ease-out, ease),
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.assistant-source:hover {
  transform: translate3d(0, -1px, 0);
  background: var(--ui-bg);
  border-color: var(--ui-primary);
}

.assistant-message--user .assistant-source {
  background: rgba(255, 255, 255, 0.14);
  border-color: rgba(255, 255, 255, 0.12);
}

.assistant-message--user .assistant-source:hover {
  background: rgba(255, 255, 255, 0.22);
  border-color: rgba(255, 255, 255, 0.24);
}

.assistant-source span {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.68rem;
  font-weight: 700;
}

.assistant-source--overflow {
  cursor: default;
  justify-content: center;
}

.assistant-source--overflow:hover {
  transform: none;
}

.assistant-suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  padding: 0 1.15rem 0.75rem;
}

.assistant-suggestion {
  border: 1px solid var(--ui-border-accented);
  border-radius: 999px;
  background: var(--ui-bg-muted);
  color: var(--ui-text-highlighted);
  padding: 0.46rem 0.8rem;
  font-size: 0.74rem;
  line-height: 1.2;
  cursor: pointer;
  transition:
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-fast, 150ms) var(--ease-out, ease);
}

.assistant-suggestion:hover {
  color: var(--ui-primary);
  border-color: var(--ui-primary);
  background: var(--ui-bg);
  transform: translate3d(0, -1px, 0);
}

.assistant-suggestion:active {
  transform: scale(0.97);
}

.assistant-footer {
  padding: 0.45rem 1.15rem 0.95rem;
  background: var(--ui-bg-muted);
  border-top: 1px solid var(--ui-border);
}

.assistant-resize-handle {
  position: absolute;
  left: 0.72rem;
  bottom: 0.68rem;
  width: 1.7rem;
  height: 1.7rem;
  border: 0;
  padding: 0;
  display: inline-flex;
  align-items: flex-end;
  justify-content: center;
  gap: 0.14rem;
  background: transparent;
  pointer-events: auto;
  cursor: nesw-resize;
  opacity: 0.7;
  transition:
    opacity 0.18s ease,
    transform 0.18s ease;
}

.assistant-resize-handle:hover {
  opacity: 1;
  transform: translate(-1px, 1px);
}

.assistant-resize-handle span {
  width: 0.28rem;
  border-radius: 999px;
  background: var(--ui-text-muted);
  opacity: 0.6;
  transform: rotate(38deg);
}

.assistant-resize-handle span:nth-child(1) {
  height: 0.46rem;
}

.assistant-resize-handle span:nth-child(2) {
  height: 0.66rem;
}

.assistant-resize-handle span:nth-child(3) {
  height: 0.9rem;
}

.assistant-composer {
  display: flex;
  align-items: flex-end;
  gap: 0.5rem;
  padding: 0.32rem;
  border: 1px solid var(--ui-border-accented);
  border-radius: 999px;
  background: var(--ui-bg);
  box-shadow: var(--shadow-sm);
  transition:
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    box-shadow var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.assistant-composer:focus-within {
  border-color: var(--ui-primary);
  box-shadow: 0 0 0 3px var(--focus-ring);
}

.assistant-input {
  flex: 1 1 auto;
  min-height: 2.2rem;
  max-height: 7.5rem;
  border: 0;
  background: transparent;
  color: var(--ui-text-highlighted);
  font-size: 0.88rem;
  line-height: 1.38;
  outline: none;
  resize: none;
  padding: 0.5rem 0.78rem;
}

.assistant-input::placeholder {
  color: var(--ui-text-muted);
}

.assistant-send {
  width: 2.35rem;
  height: 2.35rem;
  border: 0;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  color: var(--ui-text-muted);
  background: var(--ui-bg-elevated);
  transform: scale(0.95);
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-fast, 150ms) var(--ease-spring, ease),
    box-shadow var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.assistant-send--enabled {
  background: var(--accent-gradient);
  color: var(--ui-text-inverted);
  transform: scale(1);
  box-shadow: var(--accent-shadow);
}

.assistant-send svg {
  width: 1.02rem;
  height: 1.02rem;
}

.assistant-meta {
  margin: 0.65rem 0 0;
  color: var(--ui-text-muted);
  font-size: 0.65rem;
  font-weight: 600;
  letter-spacing: 0.01em;
  text-align: center;
}

.assistant-launcher-wrap {
  position: fixed;
  left: 0;
  top: 0;
  z-index: 72;
  pointer-events: none;
  will-change: transform;
  transition: transform var(--dur-fast, 150ms) var(--ease-out, cubic-bezier(0.22, 1, 0.36, 1));
}

.assistant-launcher-wrap.is-dragging {
  transition: none !important;
}

.assistant-launcher {
  position: relative;
  width: 3.75rem;
  height: 3.75rem;
  border: 1px solid var(--ui-border-accented);
  border-radius: 999px;
  background: var(--ui-bg);
  backdrop-filter: blur(20px) saturate(1.18);
  box-shadow: var(--shadow-md);
  color: var(--ui-primary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: grab;
  pointer-events: auto;
  user-select: none;
  touch-action: none;
  isolation: isolate;
  transition:
    transform var(--dur-fast, 150ms) var(--ease-out, ease),
    box-shadow var(--dur-fast, 150ms) var(--ease-standard, ease),
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.assistant-launcher::before {
  content: "";
  position: absolute;
  inset: 0.34rem;
  border-radius: 999px;
  background: radial-gradient(circle at 32% 30%, color-mix(in srgb, var(--ui-primary) 18%, transparent) 0%, transparent 72%);
  z-index: 0;
}

.assistant-launcher::after {
  content: "";
  position: absolute;
  right: 0.55rem;
  top: 0.58rem;
  width: 0.42rem;
  height: 0.42rem;
  border-radius: 999px;
  background: var(--ui-primary);
  box-shadow: 0 0 0 0.14rem var(--ui-bg);
  z-index: 2;
}

.assistant-launcher:hover {
  transform: translate3d(0, -2px, 0) scale(1.02);
  border-color: var(--ui-primary);
}

.assistant-launcher:active {
  cursor: grabbing;
  transform: scale(0.96);
}

.assistant-launcher-wrap.is-dragging .assistant-launcher {
  cursor: grabbing;
  transform: scale(1.04);
  transition: none;
}

.assistant-launcher-icon {
  position: relative;
  z-index: 1;
  width: 2.22rem;
  height: 2.22rem;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--ui-bg-muted);
  overflow: hidden;
}

.assistant-launcher-icon img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.assistant-panel-enter-active,
.assistant-teaser-enter-active {
  transition:
    opacity var(--dur-base, 220ms) var(--ease-out, cubic-bezier(0.22, 1, 0.36, 1)),
    transform var(--dur-panel, 260ms) var(--ease-out, cubic-bezier(0.22, 1, 0.36, 1));
}

.assistant-panel-leave-active,
.assistant-teaser-leave-active {
  transition:
    opacity var(--dur-exit, 135ms) var(--ease-in, ease),
    transform var(--dur-exit, 135ms) var(--ease-in, ease);
}

.assistant-panel-enter-from,
.assistant-panel-leave-to,
.assistant-teaser-enter-from,
.assistant-teaser-leave-to {
  opacity: 0;
  transform: translate3d(0, 10px, 0) scale(0.97);
}

@media (prefers-reduced-motion: reduce) {
  .assistant-panel-enter-from,
  .assistant-panel-leave-to,
  .assistant-teaser-enter-from,
  .assistant-teaser-leave-to,
  .assistant-launcher:hover,
  .assistant-launcher:active,
  .assistant-suggestion:hover {
    transform: none;
  }

  .assistant-bubble--loading span {
    animation: none;
    opacity: 0.72;
  }
}

@keyframes assistant-pulse {
  0%,
  100% {
    opacity: 0.28;
    transform: translateY(0);
  }
  50% {
    opacity: 1;
    transform: translateY(-1px);
  }
}

@media (max-width: 640px) {
  .assistant-panel {
    left: 0.75rem;
    right: 0.75rem;
    bottom: 5.7rem;
    top: auto;
    width: auto;
    max-height: min(78vh, 44rem);
    border-radius: 1.8rem;
  }

  .assistant-header,
  .assistant-info,
  .assistant-body,
  .assistant-suggestions,
  .assistant-footer {
    padding-left: 1rem;
    padding-right: 1rem;
  }

  .assistant-header {
    padding-top: 0.95rem;
    padding-bottom: 0.7rem;
  }

  .assistant-bubble {
    width: min(100%, 92%);
  }

  .assistant-launcher {
    width: 3.35rem;
    height: 3.35rem;
  }

  .assistant-teaser {
    max-width: min(15rem, calc(100vw - 1.5rem));
    font-size: 0.8rem;
    padding: 0.74rem 0.82rem;
  }
}
</style>
