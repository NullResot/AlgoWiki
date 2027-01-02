<template>
  <button
    v-if="config.enabled && !floating"
    ref="triggerRef"
    type="button"
    class="assistant-trigger"
    aria-label="打开 AlgoWiki 助手"
    :aria-expanded="isOpen"
    :title="config.teaser_message || '询问站内助手'"
    @click="handleLauncherClick"
  >
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.75" aria-hidden="true">
      <path d="M19 12v3a3 3 0 0 1-3 3H9l-5 3V7a3 3 0 0 1 3-3h5M8 10h4m-4 4h7M18 1l1.4 3.6L23 6l-3.6 1.4L18 11l-1.4-3.6L13 6l3.6-1.4Z" />
    </svg>
    <span>问助手</span>
  </button>
  <Teleport to="body">
  <div v-if="config.enabled" class="assistant-root">
    <Transition name="assistant-panel">
      <section
        v-if="isOpen"
        ref="panelRef"
        class="assistant-panel"
        :aria-modal="isMobile"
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
              <p class="assistant-kicker">站内助手</p>
              <h3>{{ config.assistant_name }}</h3>
            </div>
          </div>

          <div class="assistant-header-actions">
            <button type="button" class="assistant-clear" :aria-pressed="floating" @click="toggleFloating">
              {{ floating ? "移到顶栏" : "悬浮" }}
            </button>
            <button
              v-if="hasConversationMessages && !loading"
              type="button"
              class="assistant-clear"
              aria-label="清空对话"
              title="清空当前对话"
              @click="clearConversation"
            >
              清空
            </button>
            <button type="button" class="assistant-close" aria-label="关闭助手" @click="closePanel">
              <svg viewBox="0 0 20 20" focusable="false" aria-hidden="true">
                <path
                  d="M5.3 5.3a1 1 0 011.4 0L10 8.6l3.3-3.3a1 1 0 111.4 1.4L11.4 10l3.3 3.3a1 1 0 01-1.4 1.4L10 11.4l-3.3 3.3a1 1 0 01-1.4-1.4L8.6 10 5.3 6.7a1 1 0 010-1.4z"
                  fill="currentColor"
                />
              </svg>
            </button>
          </div>
        </header>

        <div class="assistant-info">
          <svg viewBox="0 0 20 20" focusable="false" aria-hidden="true">
            <path
              d="M10 1.7a8.3 8.3 0 110 16.6 8.3 8.3 0 010-16.6zm0 1.8a6.5 6.5 0 100 13 6.5 6.5 0 000-13zm0 8a.9.9 0 01.9.9v2.2a.9.9 0 11-1.8 0v-2.2a.9.9 0 01.9-.9zm0-4.5a1.1 1.1 0 110 2.2 1.1 1.1 0 010-2.2z"
              fill="currentColor"
            />
          </svg>
          <label v-if="pageContext.current_title" class="context-label">
            <input type="checkbox" v-model="useContext" />
            <span :title="pageContext.current_title">参考当前页「{{ pageContext.current_title }}」</span>
          </label>
          <span v-else>根据站内公开内容回答，附可查看的来源。</span>
        </div>

        <div ref="messageListRef" class="assistant-body" role="log" aria-live="polite">
          <article
            v-for="item in messages"
            :key="item.id"
            class="assistant-message"
            :class="`assistant-message--${item.role}`"
          >
            <div class="assistant-bubble">
              <RichText v-if="item.role === 'assistant' && !item.isWelcome && !item.failed && !item.calendar && hasMarkup(item.content)" :text="item.content" />
              <p v-else :class="{ 'calendar-response': item.calendar }">{{ item.content }}</p>
              <button
                v-if="(item.failed || item.clarify) && !loading"
                type="button"
                class="assistant-clear"
                @click="prepareQuestion(item.failed || item.clarify)"
              >
                {{ item.clarify ? "补充原问题" : "重新编辑问题" }}
              </button>

              <div v-if="getUniqueSources(item).length" class="assistant-sources">
                <strong>{{ item.failed ? "相关站内资料" : "对应来源" }}</strong>
                <a
                  v-for="source in getUniqueSources(item)"
                  :key="`${item.id}-${source.url}-${source.title}`"
                  class="assistant-source"
                  :href="sanitizeHref(source.url, { allowRelative: true }) || undefined"
                  :target="isInternalSourceUrl(source.url) ? undefined : '_blank'"
                  rel="noopener noreferrer"
                  :title="source.title"
                  @click="handleSourceClick(source, $event)"
                >
                  <span>{{ sourceLabel(item, source) }}</span>
                </a>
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
          <button
            v-for="question in suggestions"
            :key="question"
            type="button"
            class="assistant-suggestion"
            @click="prepareQuestion(question)"
          >
            {{ question }}
          </button>
        </div>

        <form class="assistant-footer" @submit.prevent="submitMessage()">
          <div class="assistant-composer">
            <textarea
              ref="inputRef"
              v-model="draft"
              class="assistant-input"
              rows="1"
              maxlength="1500"
              aria-label="向站内助手提问"
              placeholder="问术语、赛制或站内资料…"
              @input="handleComposerInput"
              @keydown="handleComposerKeydown"
            ></textarea>

            <button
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
            </button>
          </div>

          <p class="assistant-meta">{{ helperText }}</p>
        </form>

        <button
          v-if="!isMobile"
          type="button"
          class="assistant-resize-handle"
          aria-label="调整对话框大小"
          @pointerdown.stop.prevent="startResize"
        >
          <span></span>
          <span></span>
          <span></span>
        </button>
      </section>
    </Transition>

    <div
      v-if="floating && !isOpen"
      class="assistant-launcher-wrap"
      :class="{ 'is-dragging': dragState.active }"
      :style="launcherStyle"
    >
      <button
        type="button"
        ref="triggerRef"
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
      </button>
    </div>
  </div>
  </Teleport>
</template>

<script setup>
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { captchaErrorMessage, getCaptchaProof, isCaptchaCanceled } from "../composables/useCaptcha";
import api from "../services/api";
import { hasActiveOverlay, useOverlayA11y } from "../composables/useOverlayA11y";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { sanitizeHref, sanitizeInternalPath } from "../utils/url";
import { fragmentId, goToReadingTarget, safeScrollIntoView } from "../utils/motion";
import { sectionTitle } from "../utils/training";

const RichText = defineAsyncComponent(() => import("./RichText.vue"));
const emit = defineEmits(["opened"]);
const { competitionZoneNav } = useCompetitionZoneNav();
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
const STORAGE_KEYS = {
  session: "algowiki_assistant_session_id_v1",
  position: "algowiki_assistant_position_v1",
  size: "algowiki_assistant_panel_size_v1",
  floating: "algowiki_assistant_floating",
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
const floating = ref(false);
const panelRef = ref(null);
const triggerRef = ref(null);
const useContext = ref(true);
const pageContext = ref({});
let generation = 0;
let pendingChat;
try {
  floating.value = localStorage.getItem(STORAGE_KEYS.floating) === "1";
} catch { /* Default to the header. */ }

function toggleFloating() {
  floating.value = !floating.value;
  try { localStorage.setItem(STORAGE_KEYS.floating, floating.value ? "1" : "0"); } catch { /* Session only */ }
}
const suppressNextClick = ref(false);
const inputRef = ref(null);
const messageListRef = ref(null);
const sessionId = ref("");
let messageSeed = 1;

const launcherStyle = computed(() => ({
  transform: `translate3d(${position.x}px, ${position.y}px, 0)`,
}));

const isMobile = computed(() => viewport.width <= 640 || viewport.height <= 480);
// closePanel owns the trigger focus. A second delayed restore would steal focus
// from a source that opened on the same page (for example another contest).
useOverlayA11y({
  isOpen: () => isOpen.value && isMobile.value, onClose: closePanel,
  containerRef: panelRef, restoreFocus: false,
});
const panelStyle = computed(() => {
  if (isMobile.value) {
    return { inset: "max(8px, env(safe-area-inset-top)) 8px max(8px, env(safe-area-inset-bottom))",
      maxHeight: "none", height: "auto", width: "auto" };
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
    left: (floating.value ? left : viewport.width - width - VIEWPORT_MARGIN) + "px",
    bottom: (floating.value ? bottom : VIEWPORT_MARGIN) + "px",
  };
});

const hasConversationMessages = computed(() =>
  messages.value.some((item) => item.role === "user" || !item.isWelcome)
);

const suggestions = computed(() => {
  const section = competitionZoneNav.value.find((item) => item.key === route.query.tab)?.builtin_view;
  const page = route.name === "competitions" ? section : route.name;
  const reading = useContext.value && pageContext.value.current_path?.startsWith("/wiki/")
    ? ["这篇文章的重点是什么？", "这篇文章里有哪些容易混淆的概念？"]
    : ["刚进校队，从哪篇文章看起？", "群里说的 VP 是什么？"];
  const questions = {
    home: ["刚进校队，从哪篇文章看起？", "群里说的 VP 是什么？", "最近有哪些线上比赛？"],
    wiki: reading,
    article: reading,
    practice: ["怎么查往届赛站资料？", "怎么收藏赛事资料？", "我提交的赛事资料在哪看审核结果？"],
    calendar: [
      ...(useContext.value && pageContext.value.current_path?.includes("&event=") ? ["这场比赛几点结束？"] : []),
      "最近有哪些线上比赛？", "比赛时间怎么加到日历？",
    ],
    schedule: ["最近有哪些线下比赛？", "ICPC 是什么赛制？"],
    notice: ["最近有哪些线下比赛？", "赛事公告和赛程有什么区别？"],
    tricks: ["二分查找有哪些注意事项？", "有哪些图论技巧？"],
    pulse: ["在哪里看往期讨论？", "怎么参与今日投票？"],
  }[page] || [];
  return [...new Set([...questions, ...config.suggested_questions])].slice(0, 4);
});
const showSuggestions = computed(() => !loading.value && !hasConversationMessages.value && suggestions.value.length > 0);

const helperText = computed(() => {
  const remaining = 1500 - String(draft.value || "").length;
  return `Enter 发送，Shift + Enter 换行 · 剩余 ${remaining} 字`;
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
  try { window.localStorage.setItem(STORAGE_KEYS.position, JSON.stringify({ x: position.x, y: position.y })); } catch { /* Session only */ }
}

function persistPanelSize() {
  if (typeof window === "undefined") return;
  try { window.localStorage.setItem(STORAGE_KEYS.size, JSON.stringify({ width: panelSize.width, height: panelSize.height })); } catch { /* Session only */ }
}

function getOrCreateSessionId() {
  if (typeof window === "undefined") {
    return "assistant-session-server";
  }

  try {
    const existing = window.localStorage.getItem(STORAGE_KEYS.session);
    if (existing) return existing;
  } catch { /* Session stays in memory. */ }

  const generated =
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `assistant-${Date.now()}-${Math.random().toString(16).slice(2)}`;
  try { window.localStorage.setItem(STORAGE_KEYS.session, generated); } catch { /* Session only */ }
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
    .filter((item) => !item.failed && !item.isWelcome && !item.unsent && !item.localOnly)
    .slice(-8)
    .map((item) => ({
      role: item.role,
      content: String(item.content || "").slice(0, 1500),
    }));
}

function buildPageContextPayload() {
  const currentPath = String(route.path || "").split(/[?#]/, 1)[0];
  if (currentPath.startsWith("/manage") || currentPath.startsWith("/review")) return {};
  if (["wiki", "article"].includes(route.name)) {
    const heading = document.querySelector("main .article-header h1[data-public-id]");
    const id = heading?.dataset.publicId;
    if (id && /^\d+$/.test(id)) {
      return { current_path: "/wiki/" + id, current_title: heading.textContent.trim().slice(0, 120) };
    }
  }
  if (route.name === "competitions") {
    const section = competitionZoneNav.value.find((item) => item.key === route.query.tab && item.target_type === "builtin");
    const id = route.query.event;
    const calendarEvent = section?.builtin_view === "calendar" && typeof id === "string" && /^[1-9]\d{0,17}$/.test(id)
      ? document.getElementById("calendar-event-" + id) : null;
    if (calendarEvent?.classList.contains("focused")) {
      return {
        current_path: "/competitions?tab=" + encodeURIComponent(section.key) + "&event=" + id,
        current_title: (calendarEvent.querySelector("h3")?.textContent?.trim() || sectionTitle(section)).slice(0, 120),
      };
    }
    const detail = document.querySelector("main .round[data-practice-id]");
    if (section?.builtin_view === "practice" && detail && detail.dataset.practiceId === route.query.practice) {
      return {
        current_path: "/competitions?tab=" + encodeURIComponent(section.key) + "&practice=" + detail.dataset.practiceId,
        current_title: String(detail.dataset.practiceTitle || section.title).slice(0, 120),
      };
    }
    if (section) return {
      current_path: "/competitions?tab=" + encodeURIComponent(section.key),
      current_title: sectionTitle(section).slice(0, 120),
    };
  }
  return {};
}

function hasMarkup(text) {
  return /[\\$*_#\[\]\x60]|^[-+>] |^\d+\. /m.test(text);
}

function normalizeSourceTitle(source) {
  return String(source?.title || "")
    .replace(/\s+/g, " ")
    .trim();
}

function sourceLabel(item, source) {
  if (source.source_type === "official_rule") return source.title + " ↗";
  if (item.sources.length === 1) {
    if (source.source_type === "competition_calendar") return "在赛历中查看这场比赛 →";
    if (source.source_type === "competition_schedule") return "查看这场线下赛 →";
    if (source.url.startsWith("/wiki/") && source.url.includes("?term=")) return "在原文中查看词条 →";
  }
  return source.title;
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
  const eventId = route.query.event;
  const sameCalendarEvent = route.fullPath === url && source.source_type === "competition_calendar"
    && String(source.source_id) === eventId;
  closePanel();
  await nextTick();
  if (sameCalendarEvent) {
    const target = document.getElementById("calendar-event-" + eventId);
    target?.focus({ preventScroll: true });
    safeScrollIntoView(target, { block: "center" });
    return;
  }
  const sameSection = route.fullPath === router.resolve(url).fullPath;
  await router.push(url);
  // The article mounts and focuses its own heading after rendering. Repeating
  // the same link does not trigger a route change, so handle that here.
  if (url.includes("#") && (sameSection || route.name !== "article")) {
    const destination = route.fullPath;
    window.setTimeout(() => {
      if (route.fullPath !== destination || isOpen.value) return;
      const anchorId = fragmentId(route.hash);
      if (!anchorId) return;
      const target =
        document.getElementById(anchorId) ||
        document.getElementById(`user-content-heading-${anchorId.replace(/^heading-/, "")}`) ||
        document.getElementById(`user-content-${anchorId}`);
      goToReadingTarget(target);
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
  const node = inputRef.value;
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
  inputRef.value?.focus?.();
}

async function openPanel() {
  emit("opened");
  pageContext.value = buildPageContextPayload();
  isOpen.value = true;
  await focusInput();
  await scrollToBottom();
}

function closePanel() {
  isOpen.value = false;
  nextTick(() => triggerRef.value?.focus({ preventScroll: true }));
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
  if (!event.isComposing && event.keyCode !== 229 && event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    submitMessage();
  }
}

async function submitMessage(nextMessage = "") {
  const message = String(nextMessage || draft.value || "").trim();
  if (!message || loading.value || !config.enabled) return;

  const current = ++generation;
  const context = useContext.value ? pageContext.value : {};
  loading.value = true;
  let captcha = null;
  try {
    captcha = await getCaptchaProof("assistant_chat");
    if (current !== generation) return;
  } catch (error) {
    if (current !== generation) return;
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
  const questionId = messageSeed;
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
    if (current !== generation) return;
    pendingChat = new AbortController();
    const signal = pendingChat.signal;
    const { data } = await api.post("/assistant/chat/", {
      message,
      history,
      session_id: activeSessionId,
      captcha,
      ...context,
    }, { signal, timeout: 60000 });
    if (current !== generation) return;
    // Keep built-in lookups out of the history sent with a later model call.
    const localOnly = String(data?.model || "").startsWith("builtin-");
    const question = messages.value.find((item) => item.id === questionId);
    if (question) question.localOnly = localOnly;
    messages.value.push({
      id: messageSeed++,
      role: "assistant",
      localOnly,
      calendar: data?.model === "builtin-competition-brief",
      clarify: data?.model === "builtin-no-source" ? message : "",
      content: String(data?.answer || "").trim() || "当前没有可用回答。",
      sources: Array.isArray(data?.sources) ? data.sources : [],
      isWelcome: false,
    });
    await scrollToBottom();
  } catch (error) {
    if (current !== generation) return;
    const question = messages.value.find((item) => item.id === questionId);
    if (question) question.unsent = true;
    const links = error?.response?.data?.sources;
    const detail = links?.length
      ? "助手暂时无法生成回答。可以先查看下方资料，或调整问题后重试。"
      : normalizeErrorText(error);
    messages.value.push({
      id: messageSeed++,
      role: "assistant",
      content: detail,
      failed: message,
      sources: Array.isArray(links) ? links : [],
      isWelcome: false,
    });
    if (!isOpen.value) ui.error(detail);
    await scrollToBottom();
  } finally {
    if (current === generation) {
      loading.value = false;
      pendingChat = null;
      if (isOpen.value) await focusInput();
    }
  }
}

async function prepareQuestion(question) {
  if (draft.value.trim() && draft.value.trim() !== question.trim()) {
    const current = generation;
    const replace = await ui.confirm({
      title: "替换正在写的问题？",
      message: "输入框里还有未发送的文字。",
      confirmText: "替换",
      cancelText: "保留原文",
    });
    if (!replace || current !== generation || !isOpen.value) return;
  }
  draft.value = question;
  await focusInput();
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
  if (event.key === "Escape" && isOpen.value && !hasActiveOverlay() && !event.defaultPrevented) {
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
    generation += 1;
    pendingChat?.abort();
    loading.value = false;
    sessionId.value = "";
    draft.value = "";
    seedWelcomeMessage();
  }
);

watch(
  () => route.fullPath,
  () => {
    pageContext.value = {};
    if (isOpen.value) closePanel();
  }
);

onMounted(() => {
  clampLauncherPosition();
  clampPanelSize();
  loadAssistantConfig();
  window.addEventListener("resize", handleResize);
  window.addEventListener("keydown", handleKeydown);
});

onBeforeUnmount(() => {
  stopDrag();
  generation += 1;
  pendingChat?.abort();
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
  grid-template-columns: minmax(0, 1fr);
  grid-template-rows: auto auto minmax(0, 1fr) auto auto;
  overflow: hidden;
  border-radius: 1.75rem;
  border: 1px solid var(--panel-border-strong);
  background: var(--surface-overlay);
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

.assistant-trigger {
  min-width: 36px; min-height: 36px; display: inline-flex; align-items: center; gap: 6px;
  justify-content: center; border: 1px solid var(--panel-border); background: var(--surface-strong);
  padding: 7px 10px; color: var(--accent); font-size: 14px; border-radius: 10px;
  white-space: nowrap; cursor: pointer; flex: none;
}
.assistant-trigger:hover { background: var(--accent-soft); }
.context-label { display: flex; min-width: 0; align-items: center; cursor: pointer; gap: 5px; }
.context-label span {
  display: -webkit-box;
  min-width: 0;
  overflow: hidden;
  overflow-wrap: anywhere;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.context-label input { accent-color: var(--accent); }
@media (max-width: 1460px) {
  .assistant-trigger span { display: none; }
  .assistant-trigger { padding: 6px; }
}

.assistant-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
  padding: 1.05rem 1.2rem 0.75rem;
  border-bottom: 1px solid var(--hairline);
}

.assistant-header-actions {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 6px;
}

.assistant-clear {
  border: 1px solid var(--hairline);
  border-radius: 999px;
  padding: 5px 10px;
  background: var(--surface-soft);
  color: var(--text-soft);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.assistant-clear:hover {
  color: var(--text-strong);
  background: var(--surface-strong);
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
  background: var(--surface-soft);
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
  color: var(--text-quiet);
  font-size: 0.62rem;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.assistant-header-copy > div:last-child { min-width: 0; }
.assistant-header h3 {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  margin: 0;
  color: var(--text-strong);
  font-size: clamp(1.12rem, 1.8vw, 1.34rem);
  line-height: 1.1;
  letter-spacing: -0.025em;
}

.assistant-close {
  width: 2.15rem;
  height: 2.15rem;
  border: 1px solid var(--hairline);
  border-radius: 999px;
  background: var(--surface-soft);
  color: var(--text-soft);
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
  background: var(--surface-strong);
  color: var(--text-strong);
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
  min-width: 0;
  align-items: center;
  gap: 0.45rem;
  padding: 0.62rem 1.2rem;
  color: var(--text-quiet);
  font-size: 0.74rem;
  background: var(--surface-soft);
  border-bottom: 1px solid var(--hairline);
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
  background: var(--surface-soft);
  border: 1px solid var(--hairline);
  color: var(--text);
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
  color: var(--accent-contrast);
  border-top-right-radius: 0.52rem;
}

.assistant-bubble :deep(p),
.assistant-bubble :deep(ol),
.assistant-bubble :deep(ul),
.assistant-bubble :deep(pre),
.assistant-bubble :deep(blockquote) {
  margin: 0;
}

.calendar-response { white-space: pre-line; font-variant-numeric: tabular-nums; }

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
  background: var(--accent);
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
  border-top: 1px solid var(--hairline);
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
  min-height: 2.25rem;
  padding: 0.24rem 0.6rem;
  border-radius: 999px;
  text-decoration: none;
  color: inherit;
  background: var(--surface-strong);
  border: 1px solid var(--hairline);
  transition:
    transform var(--dur-fast, 150ms) var(--ease-out, ease),
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.assistant-source:hover {
  transform: translate3d(0, -1px, 0);
  background: var(--surface-overlay);
  border-color: var(--accent);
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
  font-size: 0.8rem;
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
  border: 1px solid var(--hairline-strong);
  border-radius: 999px;
  background: var(--surface-soft);
  color: var(--text);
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
  color: var(--accent);
  border-color: var(--accent);
  background: var(--surface-strong);
  transform: translate3d(0, -1px, 0);
}

.assistant-suggestion:active {
  transform: scale(0.97);
}

.assistant-footer {
  grid-row: 5;
  padding: 0.45rem 1.15rem 0.95rem;
  background: var(--surface-soft);
  border-top: 1px solid var(--hairline);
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
  background: var(--text-quiet);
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
  border: 1px solid var(--input-border);
  border-radius: 999px;
  background: var(--input-bg);
  box-shadow: var(--shadow-sm);
  transition:
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    box-shadow var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.assistant-composer:focus-within {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--input-focus);
}

.assistant-input {
  flex: 1 1 auto;
  min-height: 2.2rem;
  max-height: 7.5rem;
  border: 0;
  background: transparent;
  color: var(--text);
  font-size: 0.88rem;
  line-height: 1.38;
  outline: none;
  resize: none;
  padding: 0.5rem 0.78rem;
}

.assistant-input::placeholder {
  color: var(--text-quiet);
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
  color: var(--text-quiet);
  background: var(--surface-chip);
  transform: scale(0.95);
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-fast, 150ms) var(--ease-spring, ease),
    box-shadow var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.assistant-send--enabled {
  background: var(--accent-gradient);
  color: var(--accent-contrast);
  transform: scale(1);
  box-shadow: var(--accent-shadow);
}

.assistant-send svg {
  width: 1.02rem;
  height: 1.02rem;
}

.assistant-meta {
  margin: 0.65rem 0 0;
  color: var(--text-quiet);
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
  border: 1px solid var(--panel-border-strong);
  border-radius: 999px;
  background: var(--surface-overlay);
  backdrop-filter: blur(20px) saturate(1.18);
  box-shadow: var(--shadow-md);
  color: var(--accent);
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
  background: radial-gradient(circle at 32% 30%, color-mix(in srgb, var(--accent) 18%, transparent) 0%, transparent 72%);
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
  background: var(--accent);
  box-shadow: 0 0 0 0.14rem var(--surface-overlay);
  z-index: 2;
}

.assistant-launcher:hover {
  transform: translate3d(0, -2px, 0) scale(1.02);
  border-color: var(--accent);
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
  background: var(--surface-soft);
  overflow: hidden;
}

.assistant-launcher-icon img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.assistant-panel-enter-active {
  transition:
    opacity var(--dur-base, 220ms) var(--ease-out, cubic-bezier(0.22, 1, 0.36, 1)),
    transform var(--dur-panel, 260ms) var(--ease-out, cubic-bezier(0.22, 1, 0.36, 1));
}

.assistant-panel-leave-active {
  transition:
    opacity var(--dur-exit, 135ms) var(--ease-in, ease),
    transform var(--dur-exit, 135ms) var(--ease-in, ease);
}

.assistant-panel-enter-from,
.assistant-panel-leave-to {
  opacity: 0;
  transform: translate3d(0, 10px, 0) scale(0.97);
}

@media (prefers-reduced-motion: reduce) {
  .assistant-panel-enter-from,
  .assistant-panel-leave-to,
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

  .assistant-panel { border-radius: 16px; }
  .assistant-header-actions { gap: 4px; }
  .assistant-header h3 { font-size: 16px; }
  .assistant-clear { padding: 5px 6px; }
  .assistant-suggestions { max-height: 25dvh; overflow: auto; }
}
</style>
