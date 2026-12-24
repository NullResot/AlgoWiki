<template>
  <div class="topbar-shell">
    <header class="topbar">
      <div class="topbar-inner">
        <button type="button" class="menu-toggle" @click="toggleMobileMenu" aria-label="菜单">
        <span></span>
        <span></span>
        <span></span>
      </button>

      <RouterLink class="brand" :to="{ name: 'home' }" aria-label="返回 AlgoWiki 首页">
        <span class="brand-mark">
          <SiteLogo decorative />
        </span>
        <span class="brand-wordmark">AlgoWiki</span>
      </RouterLink>

      <nav class="desktop-nav" @mouseleave="handleDesktopNavLeave">
        <template v-for="item in primaryNav" :key="item.key">
          <div
            v-if="item.kind === 'dropdown'"
            class="nav-dropdown"
            :class="{ 'nav-dropdown--active': isNavActive(item) }"
            :data-dropdown-key="item.key"
            @mouseenter="openDropdown(item.key)"
            @mouseleave="scheduleCloseDropdown(item.key)"
            @focusin="openDropdown(item.key)"
            @focusout="handleDropdownFocusout(item.key, $event)"
          >
            <RouterLink :to="item.to" custom v-slot="{ href, navigate }">
              <a
                :href="href"
                class="nav-link nav-link--dropdown"
                :class="{ 'nav-link--active': isNavActive(item) }"
                @mouseenter="openDropdown(item.key)"
                @click="handleDropdownTriggerClick(item.key, navigate, $event)"
              >
                {{ item.name }}
              </a>
            </RouterLink>

            <div
              class="nav-dropdown-panel"
              :class="{ 'nav-dropdown-panel--open': openDropdownKey === item.key }"
              @mouseenter="openDropdown(item.key)"
            >
              <RouterLink
                v-for="child in item.children"
                :key="child.key"
                :to="child.to"
                custom
                v-slot="{ href, navigate }"
              >
                <a
                  :href="href"
                  class="nav-dropdown-link"
                  :class="{ 'nav-dropdown-link--active': isNavActive(child) }"
                  @click="handleDropdownNavigate(navigate, $event)"
                >
                  {{ child.name }}
                </a>
              </RouterLink>
            </div>
          </div>

          <RouterLink v-else :to="item.to" custom v-slot="{ href, navigate }">
            <a :href="href" class="nav-link" :class="{ 'nav-link--active': isNavActive(item) }" @click="navigate">
              {{ item.name }}
            </a>
          </RouterLink>
        </template>
        <a class="nav-link annual-tab" href="/replay/" target="_blank" rel="noopener noreferrer">
          <img src="/replay/trophy.svg" width="17" height="17" alt="" />年度回顾
        </a>
      </nav>

      <div class="actions">
        <PulseHeaderEntry />
        <form class="top-search" role="search" @submit.prevent="submitTopSearch">
          <span class="top-search-icon" aria-hidden="true"></span>
          <input
            ref="topSearchInputRef"
            v-model.trim="searchKeyword"
            class="top-search-input"
            type="search"
            autocomplete="off"
            placeholder="搜索全站内容"
            aria-label="搜索全站内容"
          />
          <kbd v-if="!searchKeyword" class="top-search-kbd" aria-hidden="true">/</kbd>
          <button type="submit" class="top-search-submit">搜索</button>
        </form>
        <div class="theme-anchor">
          <button
            class="theme-toggle"
            :aria-expanded="showThemePanel"
            type="button"
            @click="toggleThemePanel"
          >
            <span class="theme-toggle-swatch" :class="`theme-toggle-swatch--${theme.currentTheme}`"></span>
            <span class="theme-toggle-label">{{ activeThemeLabel }}</span>
          </button>
          <Transition name="aw-popover">
            <div v-if="showThemePanel" class="theme-panel">
              <p v-if="theme.isTemporary" class="theme-panel-note">
                脉冲剧场临时主题，离开后恢复
              </p>
              <button
                v-for="item in themeOptions"
                :key="item.id"
                type="button"
                class="theme-option"
                :class="{ 'theme-option--active': item.id === theme.currentTheme }"
                @click="applyTheme(item.id)"
              >
                <span class="theme-option-swatch" :class="`theme-option-swatch--${item.id}`"></span>
                <span class="theme-option-copy">
                  <strong>{{ item.label }}</strong>
                  <small>{{ item.name }}</small>
                </span>
              </button>
            </div>
          </Transition>
        </div>
        <RouterLink v-if="!auth.isAuthenticated" class="auth-pill" :to="authRouteTarget">登录</RouterLink>

        <template v-else>
          <button
            type="button"
            class="notify-toggle"
            :aria-expanded="showNoticePanel"
            @click="toggleNoticePanel"
          >
            通知
            <span v-if="unreadCount" class="notify-count tabular-nums">{{ unreadCount > 99 ? "99+" : unreadCount }}</span>
          </button>
          <Transition name="aw-popover">
            <div v-if="showNoticePanel" class="notify-panel">
              <div class="notify-panel-head">
                <strong>站内通知</strong>
                <button v-if="unreadCount > 0" type="button" class="notify-link" @click="markAllNotificationsRead">全部已读</button>
              </div>
              <div v-if="loadingNotifications" class="notify-empty">加载中...</div>
              <template v-else>
                <button
                  v-for="item in notifications"
                  :key="item.id"
                  type="button"
                  class="notify-item"
                  :class="{ 'notify-item--unread': !item.is_read }"
                  @click="openNotification(item)"
                >
                  <span class="notify-title">{{ item.title }}</span>
                  <span class="notify-content">{{ item.content || "点击查看详情" }}</span>
                  <span class="notify-time tabular-nums">{{ formatNotificationTime(item.created_at) }}</span>
                </button>
                <p v-if="!notifications.length" class="notify-empty">暂无通知</p>
              </template>
            </div>
          </Transition>
          <Teleport to="body">
            <Transition name="aw-modal">
              <div
                v-if="selectedNotification"
                class="notify-detail-overlay"
                @click.self="closeNotificationDetail"
              >
                <article
                  class="notify-detail-modal aw-modal-panel"
                  role="dialog"
                  aria-modal="true"
                  :aria-label="selectedNotification.title || '站内通知'"
                >
                  <header class="notify-detail-head">
                    <div class="notify-detail-copy">
                      <strong>{{ selectedNotification.title || "站内通知" }}</strong>
                      <span class="notify-detail-time tabular-nums">{{
                        formatNotificationTime(selectedNotification.created_at)
                      }}</span>
                    </div>
                    <button type="button" class="btn btn-mini" @click="closeNotificationDetail">
                      关闭
                    </button>
                  </header>
                  <section class="notify-detail-body">
                    <p class="notify-detail-content">
                      {{ selectedNotification.content || "暂无详细内容" }}
                    </p>
                  </section>
                  <footer class="notify-detail-foot">
                    <button
                      v-if="notificationDetailLink"
                      type="button"
                      class="btn btn-accent btn-mini"
                      @click="navigateFromNotificationDetail"
                    >
                      前往相关页面
                    </button>
                  </footer>
                </article>
              </div>
            </Transition>
          </Teleport>
          <button
            type="button"
            class="auth-pill user-trigger"
            :aria-expanded="showUserPanel"
            @click="toggleUserPanel"
          >{{ auth.user?.username }}</button>
          <Transition name="aw-popover">
            <div v-if="showUserPanel" class="user-panel">
              <p class="user-name">{{ auth.user?.username || "-" }}</p>
              <p class="user-meta">角色：{{ roleText(auth.user?.role) }}</p>
              <p class="user-meta">学校：{{ auth.user?.school_name || "-" }}</p>
              <p class="user-meta">注册：{{ formatJoinDate(auth.user?.date_joined) }}</p>
              <div class="user-actions">
                <RouterLink class="btn btn-mini" :to="{ name: 'profile' }" @click="closeUserPanel">个人中心</RouterLink>
                <button type="button" class="btn btn-mini" @click="logout">退出</button>
              </div>
              <div v-if="auth.isManager" class="user-admin-links">
                <RouterLink
                  v-if="auth.isManager"
                  class="btn btn-mini"
                  :to="{ name: 'review' }"
                  @click="closeUserPanel"
                >
                  审核
                </RouterLink>
                <RouterLink
                  v-if="auth.isManager"
                  class="btn btn-mini"
                  :to="{ name: 'admin' }"
                  @click="closeUserPanel"
                >
                  管理
                </RouterLink>
              </div>
            </div>
          </Transition>
        </template>
      </div>
    </div>

    <Transition name="mobile-backdrop">
      <button
        v-if="showMobileMenu"
        type="button"
        class="mobile-backdrop"
        aria-label="关闭菜单"
        @click="closeMobileMenu"
      ></button>
    </Transition>

    <Transition name="aw-sheet">
      <div
        v-if="showMobileMenu"
        class="mobile-panel"
        role="dialog"
        aria-modal="true"
        aria-label="移动端菜单"
      >
        <div class="mobile-theme-group">
          <span class="mobile-theme-label">切换主题</span>
          <span v-if="theme.isTemporary" class="mobile-theme-note">
            当前仅作用于脉冲剧场，离开后恢复
          </span>
          <div class="mobile-theme-options">
            <button
              v-for="item in themeOptions"
              :key="`mobile-theme-${item.id}`"
              type="button"
              class="mobile-theme-btn"
              :class="{ 'mobile-theme-btn--active': item.id === theme.currentTheme }"
              @click="applyTheme(item.id)"
            >
              {{ item.label }}
            </button>
          </div>
        </div>
        <form class="mobile-search-form" role="search" @submit.prevent="submitTopSearch">
          <span class="mobile-search-label">全站搜索</span>
          <div class="mobile-search-row">
            <input
              v-model.trim="searchKeyword"
              class="input mobile-search-input"
              type="search"
              autocomplete="off"
              placeholder="搜索文章、动态、赛事"
              aria-label="搜索全站内容"
            />
            <button type="submit" class="btn btn-mini btn-accent">搜索</button>
          </div>
        </form>
        <a class="mobile-link annual-tab" href="/replay/" target="_blank" rel="noopener noreferrer">
          <img src="/replay/trophy.svg" width="17" height="17" alt="" />2026 年度回顾
        </a>
        <template v-for="item in primaryNav" :key="`mobile-${item.key}`">
          <div v-if="item.kind === 'dropdown'" class="mobile-group">
            <span class="mobile-group-title">{{ item.name }}</span>
            <button
              v-for="child in item.children"
              :key="`mobile-${child.key}`"
              type="button"
              class="mobile-link mobile-link--child"
              :class="{ 'mobile-link--active': isNavActive(child) }"
              @click="navigateFromMobileMenu(child.to)"
            >
              {{ child.name }}
            </button>
          </div>

          <button
            v-else
            type="button"
            :key="`mobile-route-${item.key}`"
            class="mobile-link"
            :class="{ 'mobile-link--active': isNavActive(item) }"
            @click="navigateFromMobileMenu(item.to)"
          >
            {{ item.name }}
          </button>
        </template>
        <button
          v-if="auth.isAuthenticated"
          type="button"
          class="mobile-link mobile-link--accent"
          @click="navigateFromMobileMenu({ name: 'profile' })"
        >
          个人中心
        </button>
        <button
          v-else
          type="button"
          class="mobile-link mobile-link--accent"
          @click="navigateFromMobileMenu(authRouteTarget)"
        >
          登录 / 注册
        </button>
      </div>
    </Transition>
    </header>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import api from "../services/api";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";
import { useHeaderNav } from "../composables/useHeaderNav";
import { useOverlayA11y } from "../composables/useOverlayA11y";
import { useSectionNav } from "../composables/useSectionNav";
import SiteLogo from "./SiteLogo.vue";
import PulseHeaderEntry from "./pulse-demo/PulseHeaderEntry.vue";
import { useAuthStore } from "../stores/auth";
import { useThemeStore } from "../stores/theme";
import { resolveSafeRedirect } from "../utils/format";
import { sanitizeInternalPath } from "../utils/url";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const theme = useThemeStore();
const { sectionNav, loadSectionNav } = useSectionNav();
const { headerNav, loadHeaderNav } = useHeaderNav();
const { competitionZoneNav, loadCompetitionZoneNav } = useCompetitionZoneNav();

const showMobileMenu = ref(false);
const notifications = ref([]);
const loadingNotifications = ref(false);
const unreadCount = ref(0);
const showNoticePanel = ref(false);
const selectedNotification = ref(null);
const showUserPanel = ref(false);
const showThemePanel = ref(false);
const searchKeyword = ref("");
const topSearchInputRef = ref(null);
const openDropdownKey = ref("");
const pinnedDropdownKey = ref("");
const suppressDropdownHover = ref(false);
let unreadTimer = null;
let dropdownCloseTimer = null;
let previousDocumentOverflow = "";
let previousBodyOverflow = "";

const themeOptions = computed(() => theme.options);
const activeThemeLabel = computed(() => theme.activeTheme?.label || "Theme");
const authRouteTarget = computed(() => {
  const safePath = resolveSafeRedirect(route.fullPath);
  if (!safePath || safePath === "/") {
    return { name: "auth" };
  }
  return { name: "auth", query: { redirect: safePath } };
});
const notificationDetailLink = computed(() => {
  return sanitizeInternalPath(selectedNotification.value?.link);
});

useOverlayA11y(() => Boolean(selectedNotification.value), closeNotificationDetail);

watch(
  () => [route.name, route.query.q],
  () => {
    if (route.name === "search") {
      searchKeyword.value = String(route.query.q || "").trim();
    }
  },
  { immediate: true }
);
const preferredCompetitionWikiOrder = [
  "关键网站",
  "竞赛概念",
  "比赛介绍",
  "常见术语",
  "代码工具",
  "阶段任务",
  "关于训练",
];

function normalizeNavLabel(value) {
  return String(value || "").replace(/^\s*\d+\s*[.．、]\s*/, "").trim();
}

function getCompetitionWikiPriority(name) {
  const normalizedName = normalizeNavLabel(name);
  const index = preferredCompetitionWikiOrder.findIndex((item) => item === normalizedName);
  return index >= 0 ? index : preferredCompetitionWikiOrder.length + 100;
}

const headerSectionNav = computed(() => {
  return (sectionNav.value || [])
    .map((item) => {
      const category = item.slug || String(item.id || "");
      const normalized = normalizeNavLabel(item.label);
      return {
        key: `section-${category || item.id}`,
        name: normalized || category,
        to: { name: "wiki", query: category ? { category } : {} },
        kind: "wiki-category",
        category,
        order: Number(item.order || 0),
        normalizedName: normalized || category,
      };
    })
    .filter((item) => item.name)
    .sort((left, right) => {
      const priorityDelta =
        getCompetitionWikiPriority(left.normalizedName) - getCompetitionWikiPriority(right.normalizedName);
      if (priorityDelta !== 0) return priorityDelta;
      const orderDelta = Number(left.order || 0) - Number(right.order || 0);
      if (orderDelta !== 0) return orderDelta;
      return String(left.name || "").localeCompare(String(right.name || ""), "zh-Hans-CN");
    });
});

const preferredCompetitionWikiEntry = computed(
  () =>
    headerSectionNav.value.find(
      (item) => item.normalizedName === "关键网站" || String(item.category || "") === "key-sites"
    ) ||
    headerSectionNav.value.find((item) => item.category) ||
    null
);

const competitionWikiNav = computed(() => ({
  key: "competition-wiki",
  name: "竞赛wiki",
  to: preferredCompetitionWikiEntry.value?.to || { name: "wiki" },
  kind: "dropdown",
  routeNames: ["wiki", "article"],
  children: headerSectionNav.value,
}));

const competitionSectionNav = computed(() =>
  (competitionZoneNav.value || [])
    .map((item) => ({
      key: `competition-section-${item.key}`,
      name: item.title,
      to: { name: "competitions", query: { tab: item.key } },
      kind: "route",
      routeNames: ["competitions", "competition-calendar"],
      queryTab: item.key,
      extraSlugs: item.builtin_view === "tricks" ? ["tricks"] : [],
      targetType: item.target_type,
      builtinView: item.builtin_view,
      pageSlug: item.page_slug,
    }))
    .filter((item) => item.name && item.queryTab && item.queryTab !== "qa")
);

const preferredCompetitionSectionEntry = computed(
  () => competitionSectionNav.value.find((item) => item.queryTab) || null
);

const schoolSurveyNavEntry = {
  key: "school-surveys",
  name: "高校调研",
  to: { name: "school-surveys" },
  kind: "route",
  routeNames: ["school-surveys"],
};

const headerNavConfigMap = computed(() => {
  const map = new Map();
  for (const item of headerNav.value || []) {
    map.set(String(item.key || ""), item);
  }
  return map;
});

const primaryNav = computed(() => {
  const configuredItems = [
    {
      key: "home",
      defaultName: "首页",
      defaultDisplayOrder: 10,
      to: { name: "home" },
      kind: "route",
      routeNames: ["home"],
    },
    {
      ...competitionWikiNav.value,
      defaultName: "竞赛wiki",
      defaultDisplayOrder: 20,
    },
    {
      key: "competitions",
      defaultName: "赛事专区",
      defaultDisplayOrder: 30,
      to: preferredCompetitionSectionEntry.value?.to || { name: "competitions", query: { tab: "calendar" } },
      kind: "dropdown",
      routeNames: ["competitions", "competition-calendar"],
      extraSlugs: ["tricks"],
      children: [...competitionSectionNav.value, schoolSurveyNavEntry],
    },
    {
      key: "moments",
      defaultName: "动态",
      defaultDisplayOrder: 34,
      to: { name: "moments" },
      kind: "route",
      routeNames: ["moments"],
    },
    {
      key: "contributions",
      defaultName: "贡献榜",
      defaultDisplayOrder: 36,
      to: { name: "contributions" },
      kind: "route",
      routeNames: ["contributions"],
    },
    {
      key: "about",
      defaultName: "文档",
      defaultDisplayOrder: 40,
      to: { name: "extra", params: { slug: "about" } },
      kind: "route",
      routeNames: ["extra"],
      slug: "about",
    },
  ];

  return configuredItems
    .map((item) => {
      const config = headerNavConfigMap.value.get(String(item.key || ""));
      const configuredTitle = String(config?.title || "").trim();
      const resolvedTitle =
        item.key === "about" &&
        (!configuredTitle ||
          configuredTitle === "关于AlgoWiki" ||
          configuredTitle === "About AlgoWiki")
          ? "文档"
          : configuredTitle || item.defaultName || item.name || "";
      return {
        ...item,
        name: String(resolvedTitle).trim(),
        display_order: Number(config?.display_order ?? item.defaultDisplayOrder ?? 0),
        is_visible: config?.is_visible !== false,
      };
    })
    .filter((item) => item.name && item.is_visible)
    .sort((left, right) => {
      const orderDelta = Number(left.display_order || 0) - Number(right.display_order || 0);
      if (orderDelta !== 0) return orderDelta;
      return String(left.key || "").localeCompare(String(right.key || ""));
    });
});

function isNavActive(item) {
  if (!item) return false;
  if (item.kind === "dropdown") {
    if (Array.isArray(item.routeNames) && item.routeNames.includes(String(route.name || ""))) {
      if (Array.isArray(item.extraSlugs) && route.name === "extra" && item.extraSlugs.includes(String(route.params.slug || ""))) {
        return true;
      }
      return true;
    }
    return Array.isArray(item.children) && item.children.some((child) => isNavActive(child));
  }
  if (item.kind === "wiki-category") {
    return route.name === "wiki" && String(route.query.category || "") === String(item.category || "");
  }
  if (item.kind === "route") {
    if (item.slug) {
      return route.name === "extra" && String(route.params.slug || "") === String(item.slug);
    }
    if (Array.isArray(item.extraSlugs) && route.name === "extra") {
      return item.extraSlugs.includes(String(route.params.slug || ""));
    }
    if (item.queryTab) {
      const currentTab = String(route.query.tab || "schedule");
      return Array.isArray(item.routeNames) && item.routeNames.includes(String(route.name || "")) && currentTab === String(item.queryTab);
    }
    return Array.isArray(item.routeNames) ? item.routeNames.includes(String(route.name || "")) : route.name === item.to?.name;
  }
  return false;
}

function toggleMobileMenu() {
  pinnedDropdownKey.value = "";
  closeDropdowns();
  closeThemePanel();
  showMobileMenu.value = !showMobileMenu.value;
}

function closeMobileMenu() {
  showMobileMenu.value = false;
}

async function navigateFromMobileMenu(target) {
  showMobileMenu.value = false;
  pinnedDropdownKey.value = "";
  closeDropdowns();
  closeNoticePanel();
  closeUserPanel();
  closeThemePanel();
  if (!target) return;
  await router.push(target);
}

function closeNoticePanel() {
  showNoticePanel.value = false;
}

function closeUserPanel() {
  showUserPanel.value = false;
}

function closeThemePanel() {
  showThemePanel.value = false;
}

function clearDropdownCloseTimer() {
  if (dropdownCloseTimer) {
    window.clearTimeout(dropdownCloseTimer);
    dropdownCloseTimer = null;
  }
}

function openDropdown(key) {
  if (suppressDropdownHover.value) return;
  if (pinnedDropdownKey.value && pinnedDropdownKey.value !== String(key || "")) return;
  clearDropdownCloseTimer();
  openDropdownKey.value = String(key || "");
}

function closeDropdowns() {
  clearDropdownCloseTimer();
  openDropdownKey.value = "";
}

function scheduleCloseDropdown(key) {
  if (pinnedDropdownKey.value === String(key || "")) return;
  clearDropdownCloseTimer();
  const dropdownKey = String(key || "");
  dropdownCloseTimer = window.setTimeout(() => {
    if (openDropdownKey.value === dropdownKey) {
      openDropdownKey.value = "";
    }
    dropdownCloseTimer = null;
  }, 120);
}

function handleDropdownFocusout(key, event) {
  if (pinnedDropdownKey.value === String(key || "")) {
    return;
  }
  const nextTarget = event.relatedTarget;
  if (
    nextTarget instanceof Element &&
    nextTarget.closest(`[data-dropdown-key="${String(key || "")}"]`)
  ) {
    return;
  }
  closeDropdowns();
}

function handleDropdownNavigate(navigate, event) {
  suppressDropdownHover.value = true;
  pinnedDropdownKey.value = "";
  closeDropdowns();
  navigate(event);
  window.setTimeout(() => {
    if (document.activeElement instanceof HTMLElement) {
      document.activeElement.blur();
    }
  }, 0);
}

function handleDropdownTriggerClick(key, navigate, event) {
  const dropdownKey = String(key || "");
  clearDropdownCloseTimer();
  if (pinnedDropdownKey.value !== dropdownKey) {
    event.preventDefault();
    suppressDropdownHover.value = false;
    pinnedDropdownKey.value = dropdownKey;
    openDropdownKey.value = dropdownKey;
    return;
  }
  handleDropdownNavigate(navigate, event);
}

function handleDesktopNavLeave() {
  if (!pinnedDropdownKey.value) {
    closeDropdowns();
  }
  suppressDropdownHover.value = false;
}

function toggleUserPanel() {
  pinnedDropdownKey.value = "";
  closeDropdowns();
  showNoticePanel.value = false;
  closeThemePanel();
  showUserPanel.value = !showUserPanel.value;
}

function toggleThemePanel() {
  pinnedDropdownKey.value = "";
  closeDropdowns();
  closeNoticePanel();
  closeUserPanel();
  showThemePanel.value = !showThemePanel.value;
}

function applyTheme(themeId) {
  theme.setTheme(themeId);
  closeThemePanel();
}

async function submitTopSearch() {
  const keyword = searchKeyword.value.trim();
  if (!keyword) return;
  showMobileMenu.value = false;
  pinnedDropdownKey.value = "";
  closeDropdowns();
  closeNoticePanel();
  closeUserPanel();
  closeThemePanel();
  await router.push({ name: "search", query: { q: keyword } });
}

async function refreshUnreadCount() {
  if (!auth.isAuthenticated) {
    unreadCount.value = 0;
    return;
  }
  try {
    const { data } = await api.get("/notifications/unread-count/");
    unreadCount.value = Number(data?.count || 0);
  } catch {
    unreadCount.value = 0;
  }
}

async function loadNotifications() {
  if (!auth.isAuthenticated) return;
  loadingNotifications.value = true;
  try {
    const { data } = await api.get("/notifications/", { params: { page: 1 } });
    notifications.value = Array.isArray(data?.results) ? data.results : Array.isArray(data) ? data : [];
  } catch {
    notifications.value = [];
  } finally {
    loadingNotifications.value = false;
  }
}

function formatNotificationTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return `${date.getMonth() + 1}/${date.getDate()} ${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
}

async function openNotification(item) {
  if (!item?.id) return;
  if (!item.is_read) {
    try {
      await api.post(`/notifications/${item.id}/mark-read/`);
      item.is_read = true;
      item.read_at = new Date().toISOString();
    } catch {
      // Keep navigation flow non-blocking.
    }
  }
  await refreshUnreadCount();
  closeNoticePanel();
  selectedNotification.value = { ...item };
}

function closeNotificationDetail() {
  selectedNotification.value = null;
}

async function navigateFromNotificationDetail() {
  const link = notificationDetailLink.value;
  closeNotificationDetail();
  if (link) {
    await router.push(link);
  }
}

async function markAllNotificationsRead() {
  if (!auth.isAuthenticated) return;
  try {
    await api.post("/notifications/mark-all-read/");
    notifications.value = notifications.value.map((item) => ({
      ...item,
      is_read: true,
      read_at: item.read_at || new Date().toISOString(),
    }));
    unreadCount.value = 0;
  } catch {
    // Keep panel available even if request fails.
  }
}

async function toggleNoticePanel() {
  if (!auth.isAuthenticated) {
    router.push({ name: "auth" });
    return;
  }
  pinnedDropdownKey.value = "";
  closeDropdowns();
  showUserPanel.value = false;
  closeThemePanel();
  showNoticePanel.value = !showNoticePanel.value;
  if (showNoticePanel.value) {
    await loadNotifications();
    await refreshUnreadCount();
  }
}

function startUnreadPolling() {
  stopUnreadPolling();
  if (!auth.isAuthenticated) return;
  unreadTimer = window.setInterval(() => {
    refreshUnreadCount();
  }, 30000);
}

function stopUnreadPolling() {
  if (unreadTimer) {
    window.clearInterval(unreadTimer);
    unreadTimer = null;
  }
}

async function logout() {
  pinnedDropdownKey.value = "";
  closeDropdowns();
  closeUserPanel();
  closeNoticePanel();
  await auth.logout();
  router.push({ name: "home" });
}

function roleText(role) {
  const labels = {
    normal: "普通用户",
    school: "学校用户",
    admin: "管理员",
    superadmin: "超级管理员",
  };
  return labels[role] || role || "-";
}

function formatJoinDate(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

function handleDocumentClick(event) {
  const target = event.target;
  if (!(target instanceof Element)) return;
  if (!target.closest(".desktop-nav")) {
    pinnedDropdownKey.value = "";
    closeDropdowns();
    suppressDropdownHover.value = false;
  }
  if (!target.closest(".actions")) {
    closeNoticePanel();
    closeUserPanel();
    closeThemePanel();
  }
}

function syncMobileMenuScrollLock(isOpen) {
  if (typeof document === "undefined" || typeof window === "undefined") return;

  const root = document.documentElement;
  const body = document.body;
  const isDrawerLayout = window.matchMedia("(max-width: 1100px)").matches;

  if (isOpen && isDrawerLayout) {
    previousDocumentOverflow = root.style.overflow;
    previousBodyOverflow = body.style.overflow;
    root.style.overflow = "hidden";
    body.style.overflow = "hidden";
    return;
  }

  root.style.overflow = previousDocumentOverflow;
  body.style.overflow = previousBodyOverflow;
}

function handleViewportResize() {
  if (showMobileMenu.value && window.innerWidth > 1320) {
    showMobileMenu.value = false;
  }
  syncMobileMenuScrollLock(showMobileMenu.value);
}

watch(
  () => route.fullPath,
  () => {
    showMobileMenu.value = false;
    pinnedDropdownKey.value = "";
    closeDropdowns();
    suppressDropdownHover.value = false;
    closeNoticePanel();
    closeNotificationDetail();
    closeUserPanel();
    closeThemePanel();
  }
);

watch(showMobileMenu, (value) => {
  syncMobileMenuScrollLock(value);
});

watch(
  () => auth.isAuthenticated,
  () => {
    pinnedDropdownKey.value = "";
    closeDropdowns();
    suppressDropdownHover.value = false;
    closeNoticePanel();
    closeUserPanel();
    notifications.value = [];
    refreshUnreadCount();
    startUnreadPolling();
  },
  { immediate: true }
);

function handleGlobalShortcut(event) {
  if (event.key === "Escape") {
    if (showMobileMenu.value) {
      closeMobileMenu();
      return;
    }
    if (showNoticePanel.value || showUserPanel.value || showThemePanel.value || openDropdownKey.value) {
      pinnedDropdownKey.value = "";
      closeDropdowns();
      closeNoticePanel();
      closeUserPanel();
      closeThemePanel();
    }
    return;
  }

  const target = event.target;
  const isEditable =
    target instanceof HTMLElement &&
    (target.tagName === "INPUT" ||
      target.tagName === "TEXTAREA" ||
      target.tagName === "SELECT" ||
      target.isContentEditable);
  if (isEditable) return;

  const isCmdK = (event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k";
  const isSlash = !event.metaKey && !event.ctrlKey && !event.altKey && event.key === "/";
  if (!isCmdK && !isSlash) return;

  event.preventDefault();
  if (topSearchInputRef.value && topSearchInputRef.value.offsetParent !== null) {
    topSearchInputRef.value.focus();
    topSearchInputRef.value.select?.();
  } else {
    showMobileMenu.value = true;
  }
}

onMounted(() => {
  loadHeaderNav();
  loadSectionNav();
  loadCompetitionZoneNav();
  refreshUnreadCount();
  startUnreadPolling();
  document.addEventListener("click", handleDocumentClick);
  document.addEventListener("keydown", handleGlobalShortcut);
  window.addEventListener("resize", handleViewportResize);
});

onBeforeUnmount(() => {
  stopUnreadPolling();
  clearDropdownCloseTimer();
  syncMobileMenuScrollLock(false);
  document.removeEventListener("click", handleDocumentClick);
  document.removeEventListener("keydown", handleGlobalShortcut);
  window.removeEventListener("resize", handleViewportResize);
});
</script>

<style scoped>
.topbar-shell {
  --topbar-height: 72px;
  height: var(--topbar-height);
}

.topbar {
  --mobile-panel-top: var(--topbar-height);
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 30;
  background: var(--nav-bg);
  border-bottom: 1px solid var(--hairline);
  isolation: isolate;
}

:global(html[data-theme="midnight"] .topbar) {
  border-bottom-color: rgba(200, 167, 92, 0.18);
  background:
    radial-gradient(circle at 17% -120%, rgba(92, 174, 156, 0.14), transparent 38%),
    radial-gradient(circle at 82% 180%, rgba(137, 102, 181, 0.13), transparent 42%),
    linear-gradient(100deg, rgba(3, 9, 13, 0.97), rgba(8, 22, 26, 0.95) 46%, rgba(16, 13, 28, 0.95));
  box-shadow: 0 14px 38px rgba(0, 0, 0, 0.22);
}

.topbar::after {
  content: "";
  position: absolute;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  backdrop-filter: blur(16px) saturate(1.25);
  -webkit-backdrop-filter: blur(16px) saturate(1.25);
}

:global(html[data-theme="midnight"] .topbar::before) {
  content: "";
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background:
    radial-gradient(circle at 8% 26%, rgba(238, 236, 229, 0.42) 0 0.8px, transparent 1.5px),
    radial-gradient(circle at 31% 68%, rgba(92, 174, 156, 0.3) 0 0.8px, transparent 1.6px),
    radial-gradient(circle at 68% 22%, rgba(137, 102, 181, 0.28) 0 0.8px, transparent 1.5px),
    radial-gradient(circle at 91% 61%, rgba(200, 167, 92, 0.34) 0 0.9px, transparent 1.6px),
    linear-gradient(
      90deg,
      transparent 0%,
      rgba(200, 167, 92, 0.03) 8%,
      rgba(200, 167, 92, 0.52) 27%,
      rgba(92, 174, 156, 0.58) 49%,
      rgba(90, 153, 184, 0.55) 64%,
      rgba(137, 102, 181, 0.48) 77%,
      rgba(137, 102, 181, 0.03) 92%,
      transparent 100%
    ) bottom / 100% 1px no-repeat;
  opacity: 0.78;
}

:global(html[data-theme="midnight"] .topbar-inner) {
  position: relative;
  z-index: 1;
}

:global(html[data-theme="midnight"] .brand-wordmark) {
  color: #eeece5;
  text-shadow: 0 2px 26px rgba(92, 174, 156, 0.11);
}

:global(html[data-theme="midnight"] .top-search),
:global(html[data-theme="midnight"] .theme-toggle),
:global(html[data-theme="midnight"] .auth-pill),
:global(html[data-theme="midnight"] .notify-toggle) {
  border-color: rgba(136, 170, 166, 0.18);
  background:
    linear-gradient(135deg, rgba(13, 34, 35, 0.88), rgba(24, 19, 38, 0.84)) padding-box,
    linear-gradient(115deg, rgba(92, 174, 156, 0.2), rgba(90, 153, 184, 0.08), rgba(200, 167, 92, 0.18)) border-box;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.04),
    0 10px 28px rgba(0, 0, 0, 0.2);
}

:global(html[data-theme="midnight"] .top-search-submit) {
  color: #d8c78f;
  background: linear-gradient(135deg, rgba(11, 31, 32, 0.98), rgba(28, 22, 39, 0.96));
  box-shadow:
    inset 0 0 0 1px rgba(200, 167, 92, 0.28),
    inset 0 1px 0 rgba(238, 236, 229, 0.05),
    0 0 18px rgba(92, 174, 156, 0.06);
  transition:
    transform 160ms cubic-bezier(0.16, 1, 0.3, 1),
    filter 160ms ease,
    box-shadow 160ms ease;
}

:global(html[data-theme="midnight"] .top-search-submit:hover) {
  filter: brightness(1.12);
  box-shadow:
    inset 0 0 0 1px rgba(200, 167, 92, 0.42),
    inset 0 1px 0 rgba(238, 236, 229, 0.07),
    0 0 18px rgba(92, 174, 156, 0.09);
}

:global(html[data-theme="midnight"] .top-search-submit:focus-visible) {
  outline: 2px solid rgba(200, 167, 92, 0.7);
  outline-offset: 2px;
}

:global(html[data-theme="midnight"] .top-search-submit:active) {
  transform: scale(0.97);
}

.topbar-inner {
  width: 100%;
  height: var(--topbar-height);
  margin: 0;
  padding: 0 clamp(14px, 2vw, 32px);
  display: grid;
  grid-template-columns: auto auto minmax(0, 1fr) auto;
  align-items: center;
  gap: clamp(8px, 1vw, 14px);
  min-width: 0;
}

.menu-toggle {
  display: none;
  width: 34px;
  height: 34px;
  border: 1px solid var(--nav-pill-border);
  border-radius: 9px;
  background: var(--surface-soft);
  padding: 6px 7px;
}

.menu-toggle span {
  display: block;
  height: 2px;
  margin: 4px 0;
  background: var(--text);
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: clamp(28px, 2.2vw, 40px);
  line-height: 1;
  white-space: nowrap;
  min-width: 0;
  color: var(--text-strong);
}

.brand-mark {
  width: clamp(32px, 2.3vw, 40px);
  height: clamp(32px, 2.3vw, 40px);
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.brand-wordmark {
  display: inline-block;
  transform: translateY(1px);
}

.desktop-nav {
  display: flex;
  align-items: stretch;
  align-self: stretch;
  height: 100%;
  gap: 4px;
  min-width: 0;
  overflow: visible;
  flex-wrap: nowrap;
}

.desktop-nav > * {
  width: auto;
  height: 100%;
  min-width: max-content;
  flex: 0 0 auto;
}

.nav-link,
.mini-topic {
  display: flex;
  align-items: center;
  justify-content: center;
  width: auto;
  height: 100%;
  min-height: 100%;
  padding: 0 11px;
  font-size: 14px;
  font-weight: 500;
  color: var(--nav-link);
  white-space: nowrap;
  text-align: center;
}

.nav-link--active {
  color: var(--nav-link-active);
}

.nav-dropdown {
  --nav-dropdown-hover-pad: 14px;
  position: relative;
  display: flex;
  align-items: stretch;
  width: auto;
  height: 100%;
  padding-inline: var(--nav-dropdown-hover-pad);
  margin-inline: calc(var(--nav-dropdown-hover-pad) * -1);
}

.nav-dropdown::after {
  content: "";
  position: absolute;
  left: calc(var(--nav-dropdown-hover-pad) - 18px);
  top: 100%;
  width: 228px;
  height: 16px;
}

.nav-link--dropdown::after {
  content: "▾";
  display: inline-block;
  margin-left: 6px;
  font-size: 11px;
  transform: translateY(-1px) rotate(0deg);
  transition: transform var(--dur-fast, 150ms) var(--ease-out, ease);
}

.nav-dropdown:hover .nav-link--dropdown::after,
.nav-dropdown:focus-within .nav-link--dropdown::after {
  transform: translateY(-1px) rotate(180deg);
}

.nav-dropdown-panel {
  position: absolute;
  left: var(--nav-dropdown-hover-pad);
  top: calc(100% + 6px);
  min-width: 188px;
  padding: 10px;
  border: 1px solid var(--panel-border);
  border-radius: 14px;
  background: var(--surface-overlay);
  box-shadow: var(--shadow-md);
  display: grid;
  gap: 6px;
  opacity: 0;
  visibility: hidden;
  pointer-events: none;
  transform-origin: top left;
  transform: translate3d(0, -6px, 0) scale(0.97);
  transition:
    opacity var(--dur-fast, 150ms) var(--ease-out, cubic-bezier(0.22, 1, 0.36, 1)),
    visibility var(--dur-fast, 150ms) var(--ease-out, ease),
    transform var(--dur-fast, 150ms) var(--ease-out, cubic-bezier(0.22, 1, 0.36, 1));
  z-index: 34;
}

.nav-dropdown-panel::before {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  top: -16px;
  height: 16px;
}

.nav-dropdown-panel--open {
  opacity: 1;
  visibility: visible;
  pointer-events: auto;
  transform: translate3d(0, 0, 0) scale(1);
}

.nav-dropdown-link {
  border: 1px solid transparent;
  border-radius: 10px;
  padding: 8px 10px;
  font-size: 13px;
  color: var(--text-soft);
  background: transparent;
  transition:
    color 0.18s ease,
    background-color 0.18s ease,
    border-color 0.18s ease;
}

.nav-dropdown-link:hover,
.nav-dropdown-link--active {
  color: var(--nav-link-active);
  background: color-mix(in srgb, var(--accent) 10%, var(--surface-strong));
  border-color: color-mix(in srgb, var(--accent) 20%, transparent);
}

.actions {
  display: flex;
  align-items: center;
  gap: 8px;
  position: relative;
  min-width: 0;
  justify-self: end;
  margin-left: auto;
}

.top-search {
  width: clamp(168px, 16vw, 250px);
  min-width: 148px;
  flex: 0 1 auto;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  border: 1px solid var(--nav-pill-border);
  border-radius: 999px;
  background: var(--nav-pill-bg);
  box-shadow: var(--shadow-sm);
}

.top-search-icon {
  position: relative;
  width: 14px;
  height: 14px;
  flex: 0 0 auto;
  opacity: 0.72;
}

.top-search-icon::before {
  content: "";
  position: absolute;
  inset: 0;
  border: 1.8px solid currentColor;
  border-radius: 999px;
}

.top-search-icon::after {
  content: "";
  position: absolute;
  right: -2px;
  bottom: -1px;
  width: 6px;
  height: 1.8px;
  border-radius: 999px;
  background: currentColor;
  transform: rotate(45deg);
  transform-origin: center;
}

.top-search-input {
  flex: 1 1 auto;
  min-width: 0;
  border: 0;
  background: transparent;
  font-size: 13px;
  color: var(--text-strong);
}

.top-search-input::placeholder {
  color: var(--text-quiet);
}

.top-search-kbd {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 5px;
  border: 1px solid var(--hairline-strong);
  border-radius: 6px;
  background: var(--surface-soft);
  color: var(--text-quiet);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
}

.top-search:focus-within .top-search-kbd {
  opacity: 0;
}

.top-search-submit {
  flex: 0 0 auto;
  border: 0;
  border-radius: 999px;
  background: var(--accent-gradient);
  color: var(--accent-contrast);
  font-size: 12px;
  font-weight: 600;
  padding: 6px 12px;
}

.theme-anchor {
  position: relative;
}

.theme-toggle,
.auth-pill {
  flex: 0 0 auto;
  border: 1px solid var(--nav-pill-border);
  border-radius: 999px;
  background: var(--nav-pill-bg);
  color: var(--text-strong);
  box-shadow: var(--shadow-sm);
  padding: 8px 18px;
  font-size: 14px;
  white-space: nowrap;
}

.theme-toggle {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  padding: 8px 14px;
  cursor: pointer;
}

.top-search,
.theme-toggle,
.auth-pill,
.notify-toggle,
.mobile-theme-btn,
.menu-toggle {
  transition:
    border-color 0.18s ease,
    background-color 0.18s ease,
    box-shadow 0.18s ease,
    transform 0.18s ease;
}

.theme-toggle:hover,
.auth-pill:hover,
.notify-toggle:hover,
.mobile-theme-btn:hover,
.menu-toggle:hover {
  border-color: var(--hairline-strong);
  background: var(--surface-soft);
}

.theme-toggle:active,
.auth-pill:active,
.notify-toggle:active,
.mobile-theme-btn:active,
.menu-toggle:active {
  transform: scale(0.97);
}

.top-search:focus-within,
.theme-toggle:focus-visible,
.auth-pill:focus-visible,
.notify-toggle:focus-visible,
.mobile-theme-btn:focus-visible,
.menu-toggle:focus-visible {
  border-color: color-mix(in srgb, var(--link) 58%, var(--hairline));
  box-shadow:
    0 0 0 3px color-mix(in srgb, var(--link) 14%, transparent),
    var(--shadow-sm);
  outline: none;
}

.theme-toggle-swatch,
.theme-option-swatch {
  display: inline-flex;
  width: 16px;
  height: 16px;
  border-radius: 999px;
  border: 1px solid rgba(17, 17, 17, 0.18);
  flex: 0 0 auto;
}

.theme-toggle-swatch--modern,
.theme-option-swatch--modern {
  background: linear-gradient(135deg, #7c5cff 0%, #4b8dff 100%);
}

.theme-toggle-swatch--academic,
.theme-option-swatch--academic {
  background: linear-gradient(135deg, #111111 0%, #8a6f50 100%);
}

.theme-toggle-swatch--geek,
.theme-option-swatch--geek {
  background: linear-gradient(135deg, #ffe45c 0%, #ffca28 100%);
}

.theme-toggle-swatch--midnight,
.theme-option-swatch--midnight {
  border-color: rgba(200, 167, 92, 0.42);
  background:
    radial-gradient(circle at 28% 24%, #ddc477 0 7%, rgba(221, 196, 119, 0.3) 12%, transparent 27%),
    radial-gradient(circle at 70% 72%, rgba(137, 102, 181, 0.92), transparent 42%),
    linear-gradient(135deg, #071012 2%, #17423e 45%, #2e4360 68%, #161326 100%);
  box-shadow:
    inset -3px -3px 7px rgba(0, 0, 0, 0.52),
    inset 2px 2px 5px rgba(190, 228, 218, 0.16),
    0 0 12px rgba(92, 174, 156, 0.16);
}

.theme-toggle-label {
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.theme-panel {
  position: absolute;
  right: 0;
  top: 48px;
  width: 240px;
  transform-origin: top right;
  border: 1px solid var(--panel-border);
  border-radius: 16px;
  background: var(--surface-overlay);
  box-shadow: var(--shadow-md);
  padding: 8px;
  display: grid;
  gap: 6px;
  z-index: 36;
}

.theme-panel-note {
  margin: 0;
  padding: 7px 9px 8px;
  border-bottom: 1px solid var(--hairline);
  color: var(--text-quiet);
  font-size: 11px;
  line-height: 1.5;
}

.theme-option {
  border: 1px solid transparent;
  border-radius: 12px;
  background: transparent;
  padding: 10px 11px;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: center;
  gap: 10px;
  text-align: left;
  color: var(--text);
  cursor: pointer;
  transition:
    border-color 0.18s ease,
    background-color 0.18s ease,
    transform 0.18s ease;
}

.theme-option:hover {
  transform: translateY(-1px);
  border-color: var(--hairline-strong);
  background: var(--surface-soft);
}

.theme-option--active {
  border-color: color-mix(in srgb, var(--accent) 32%, transparent);
  background: color-mix(in srgb, var(--accent) 9%, var(--surface-strong));
}

.theme-option-copy {
  display: grid;
  gap: 2px;
}

.theme-option-copy strong {
  font-size: 13px;
  color: var(--text-strong);
}

.theme-option-copy small {
  font-size: 11px;
  color: var(--text-quiet);
}

.user-trigger {
  flex: 0 0 auto;
  cursor: pointer;
  max-width: 132px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.notify-toggle {
  flex: 0 0 auto;
  white-space: nowrap;
  border: 1px solid var(--nav-pill-border);
  border-radius: 999px;
  background: var(--nav-pill-bg);
  color: var(--text-strong);
  padding: 8px 12px;
  font-size: 13px;
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.notify-count {
  min-width: 18px;
  height: 18px;
  border-radius: 999px;
  background: var(--accent);
  color: #fff;
  font-size: 11px;
  line-height: 18px;
  text-align: center;
  padding: 0 4px;
}

.notify-panel {
  position: absolute;
  right: 116px;
  top: 44px;
  width: min(360px, calc(100vw - 28px));
  max-height: 420px;
  overflow: auto;
  transform-origin: top right;
  border: 1px solid var(--panel-border);
  border-radius: 12px;
  background: var(--surface-overlay);
  box-shadow: var(--shadow-md);
  padding: 10px;
  display: grid;
  gap: 8px;
  z-index: 35;
}

.notify-panel-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.notify-link {
  border: 0;
  background: transparent;
  color: var(--accent);
  font-size: 12px;
  cursor: pointer;
}

.notify-item {
  border: 1px solid var(--panel-border);
  border-radius: 10px;
  background: var(--surface-strong);
  padding: 9px;
  text-align: left;
  display: grid;
  gap: 3px;
  cursor: pointer;
  transition:
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.notify-item:hover {
  border-color: var(--hairline-strong);
  background: var(--surface-soft);
}

.notify-item:active {
  transform: scale(0.985);
}

.notify-item--unread {
  border-color: color-mix(in srgb, var(--accent) 35%, transparent);
  background: color-mix(in srgb, var(--accent) 10%, var(--surface-strong));
}

.notify-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-strong);
}

.notify-content {
  font-size: 12px;
  color: var(--text-soft);
}

.notify-time {
  font-size: 11px;
  color: var(--text-quiet);
}

.notify-empty {
  font-size: 12px;
  color: var(--text-quiet);
  margin: 2px 0;
}

.notify-detail-overlay {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal, 1200);
  display: grid;
  place-items: center;
  padding: 20px;
  background: color-mix(in srgb, #020617 46%, transparent);
}

.notify-detail-modal {
  width: min(560px, calc(100vw - 28px));
  max-height: min(70vh, 620px);
  overflow: auto;
  border: 1px solid var(--panel-border);
  border-radius: 18px;
  background: var(--surface-overlay);
  box-shadow: var(--shadow-md);
  padding: 18px;
  display: grid;
  gap: 14px;
}

.notify-detail-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.notify-detail-copy {
  display: grid;
  gap: 4px;
  min-width: 0;
}

.notify-detail-copy strong {
  font-size: 20px;
  line-height: 1.35;
  color: var(--text-strong);
}

.notify-detail-time {
  font-size: 12px;
  color: var(--text-quiet);
}

.notify-detail-body {
  border: 1px solid var(--hairline);
  border-radius: 14px;
  padding: 14px;
  background: var(--surface-strong);
}

.notify-detail-content {
  margin: 0;
  font-size: 14px;
  line-height: 1.72;
  color: var(--text);
  white-space: pre-wrap;
  word-break: break-word;
}

.notify-detail-foot {
  display: flex;
  justify-content: flex-end;
}

.user-panel {
  position: absolute;
  right: 0;
  top: 44px;
  width: 232px;
  transform-origin: top right;
  border: 1px solid var(--panel-border);
  border-radius: 12px;
  background: var(--surface-overlay);
  box-shadow: var(--shadow-md);
  padding: 10px;
  display: grid;
  gap: 5px;
  z-index: 36;
}

.user-name {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
}

.user-meta {
  margin: 0;
  font-size: 13px;
  color: var(--text-soft);
}

.user-actions {
  margin-top: 6px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.user-admin-links {
  margin-top: 6px;
  padding-top: 10px;
  border-top: 1px solid var(--hairline);
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.user-admin-links .btn {
  flex: 1 1 calc(50% - 4px);
}

.mobile-panel {
  display: none;
}

.mobile-backdrop {
  display: none;
}

.mobile-group {
  display: grid;
  gap: 6px;
}

.mobile-group-title {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text-quiet);
  padding: 4px 2px 0;
}

.mobile-theme-group {
  display: grid;
  gap: 8px;
  margin-bottom: 4px;
}

.mobile-theme-label {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text-quiet);
}

.mobile-theme-note {
  color: var(--text-quiet);
  font-size: 11px;
  line-height: 1.5;
}

.mobile-theme-options {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.mobile-search-form {
  display: grid;
  gap: 8px;
  margin: 2px 0 6px;
}

.mobile-search-label {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text-quiet);
}

.mobile-search-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.mobile-search-input {
  min-width: 0;
  flex: 1 1 auto;
}

.mobile-theme-btn {
  border: 1px solid var(--nav-pill-border);
  border-radius: 999px;
  background: var(--nav-pill-bg);
  color: var(--text-strong);
  padding: 7px 12px;
  font-size: 13px;
  font-weight: 600;
}

.mobile-theme-btn--active {
  background: var(--accent-gradient);
  color: var(--accent-contrast);
  border-color: transparent;
}

@media (min-width: 1321px) and (max-width: 1520px) {
  .nav-link,
  .mini-topic {
    padding: 0 9px;
    font-size: 13.5px;
  }

  .top-search-kbd {
    display: none;
  }
}

@media (max-width: 1180px) {
  .topbar-inner {
    grid-template-columns: auto auto minmax(0, 1fr) auto;
  }
}

@media (min-width: 1101px) and (max-width: 1320px) {
  .topbar-inner {
    padding-inline: 18px;
    grid-template-columns: auto auto minmax(0, 1fr) auto;
    gap: 10px;
  }

  .menu-toggle { display: block; }
  .desktop-nav,
  .top-search { display: none; }
  .actions { justify-self: end; }

  .mobile-panel {
    display: grid;
    gap: 6px;
    position: fixed;
    left: 0;
    top: var(--mobile-panel-top);
    width: min(380px, calc(100vw - 56px));
    max-width: calc(100vw - 56px);
    height: calc(100dvh - var(--mobile-panel-top));
    padding: 10px 25px 12px;
    background: var(--surface-overlay);
    box-shadow: var(--shadow-sm);
    border-top: 1px solid var(--hairline);
    border-right: 1px solid var(--hairline);
    overflow: auto;
    overscroll-behavior: contain;
    -webkit-overflow-scrolling: touch;
    z-index: 34;
  }

  .mobile-backdrop {
    display: block;
    position: fixed;
    left: 0;
    right: 0;
    top: var(--mobile-panel-top);
    bottom: 0;
    border: 0;
    margin: 0;
    padding: 0;
    background: color-mix(in srgb, var(--surface) 55%, transparent);
    z-index: 33;
  }
}

@media (max-width: 1100px) {
  .topbar-shell {
    --topbar-height: 62px;
  }

  .topbar-inner {
    padding: 0 12px;
    grid-template-columns: auto auto 1fr auto;
    gap: 10px;
  }

  .menu-toggle {
    display: block;
  }

  .brand {
    font-size: 32px;
  }

  .brand-mark {
    width: 34px;
    height: 34px;
  }

  .desktop-nav {
    display: none;
  }

  .top-search {
    display: none;
  }

  .actions {
    justify-self: end;
  }

  .notify-panel {
    position: fixed;
    left: 12px;
    right: 12px;
    top: 72px;
    width: auto;
    max-height: min(58vh, 420px);
  }

  .notify-detail-overlay {
    padding: 12px;
  }

  .notify-detail-modal {
    width: min(100%, calc(100vw - 24px));
    max-height: min(78vh, 640px);
    padding: 14px;
  }

  .user-panel {
    position: fixed;
    left: 12px;
    right: 12px;
    top: 72px;
    width: auto;
  }

  .mobile-panel {
    display: grid;
    gap: 6px;
    position: fixed;
    left: 0;
    top: var(--mobile-panel-top);
    width: min(380px, calc(100vw - 56px));
    max-width: calc(100vw - 56px);
    height: calc(100dvh - var(--mobile-panel-top));
    padding: 10px 25px 12px;
    background: var(--surface-overlay);
    box-shadow: var(--shadow-sm);
    border-top: 1px solid var(--hairline);
    border-right: 1px solid var(--hairline);
    overflow: auto;
    overscroll-behavior: contain;
    -webkit-overflow-scrolling: touch;
    z-index: 34;
  }

  .mobile-backdrop {
    display: block;
    position: fixed;
    left: 0;
    right: 0;
    top: var(--mobile-panel-top);
    bottom: 0;
    border: 0;
    margin: 0;
    padding: 0;
    background: color-mix(in srgb, var(--surface) 55%, transparent);
    z-index: 33;
  }

  .mobile-link {
    border: 0;
    font-size: 14px;
    color: var(--text-strong);
    padding: 12px 10px;
    border-radius: 12px;
    background: var(--surface-soft);
    width: 100%;
    text-align: left;
  }

  .mobile-link--child {
    margin-left: 12px;
  }

  .mobile-link--active {
    color: var(--accent);
    background: color-mix(in srgb, var(--accent) 12%, transparent);
    font-weight: 600;
  }

  .mobile-link--section {
    color: var(--accent);
    padding-top: 4px;
    padding-bottom: 4px;
  }

  .mobile-link--accent {
    color: var(--accent);
    background: color-mix(in srgb, var(--accent) 12%, transparent);
    font-weight: 600;
  }
}

@media (max-width: 620px) {
  .topbar-shell {
    --topbar-height: 58px;
  }

  .topbar-inner {
    padding: 0 10px;
    grid-template-columns: auto minmax(0, 1fr) auto;
    gap: 8px;
  }

  .auth-pill {
    padding: 7px 11px;
    font-size: 13px;
  }

  .notify-toggle {
    min-width: 42px;
    padding: 7px 9px;
    justify-content: center;
  }

  .theme-toggle {
    min-width: 42px;
    padding: 7px 9px;
    justify-content: center;
  }

  .notify-detail-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .theme-toggle-label {
    display: none;
  }

  .brand {
    font-size: 24px;
    gap: 8px;
    overflow: hidden;
  }

  .brand-wordmark {
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .brand-mark {
    width: 28px;
    height: 28px;
  }

  .actions {
    gap: 6px;
  }

  .user-trigger {
    max-width: 88px;
  }

  .notify-panel,
  .user-panel {
    top: 64px;
  }
}

@media (max-width: 480px) {
  .topbar-inner {
    padding: 0 8px;
    gap: 6px;
  }

  .brand {
    font-size: 19px;
    gap: 6px;
  }

  .brand-mark {
    width: 24px;
    height: 24px;
  }

  .actions {
    gap: 4px;
  }

  .theme-toggle,
  .notify-toggle {
    min-width: 34px;
    height: 34px;
    padding: 5px 8px;
    font-size: 12px;
  }

  .auth-pill {
    padding: 6px 9px;
    font-size: 12px;
  }

  .user-trigger {
    max-width: 72px;
  }
}

.mobile-backdrop-enter-active,
.mobile-backdrop-leave-active {
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.mobile-backdrop-enter-from,
.mobile-backdrop-leave-to {
  opacity: 0;
}

@media (prefers-reduced-motion: reduce) {
  .nav-link--dropdown::after,
  .nav-dropdown-panel,
  .theme-option {
    transition: opacity var(--dur-fast, 80ms) ease;
    transform: none !important;
  }
}

.topbar-shell .annual-tab {
  align-self: center;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 34px;
  min-height: 34px;
  gap: 6px;
  padding: 0 11px;
  border: 1px solid #455aaa;
  border-radius: 9px;
  background: #172859;
  color: #ffdf74;
  font-size: 14px;
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}
.annual-tab:hover { filter: brightness(1.2); }
.annual-tab img { image-rendering: pixelated; }
@media (min-width: 1321px) and (max-width: 1550px) {
  .top-search { width: 154px; min-width: 115px; }
  .top-search-kbd { display: none; }
}
</style>
