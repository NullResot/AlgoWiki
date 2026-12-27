<template>
  <div class="topbar-shell">
    <header class="topbar">
      <div class="topbar-inner">
        <UButton type="button" class="menu-toggle" @click="toggleMobileMenu" aria-label="菜单"
          :aria-expanded="showMobileMenu" variant="ghost"
          ><IconX v-if="showMobileMenu" /><IconMenu v-else /></UButton>

      <RouterLink class="brand" :to="{ name: 'home' }" aria-label="返回 AlgoWiki 首页">
        <span class="brand-mark">
          <SiteLogo decorative />
        </span>
        <span class="brand-wordmark">Algo<span>Wiki</span></span>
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
                  :aria-expanded="openDropdownKey === item.key"
                  :aria-controls="'menu-' + item.key"
                  @keydown.down.prevent="focusFirstLink(item.key, $event)"
                :class="{ 'nav-link--active': isNavActive(item) }"
                @mouseenter="openDropdown(item.key)"
                @click="handleDropdownTriggerClick(item.key, navigate, $event)"
              >
                {{ item.name }} <ChevronDown :size="14" />
              </a>
            </RouterLink>

            <div
              class="nav-dropdown-panel"
              :id="'menu-' + item.key"
              :inert="openDropdownKey !== item.key"
              :class="{ 'nav-dropdown-panel--open': openDropdownKey === item.key }"
              @mouseenter="openDropdown(item.key)"
            >
              <div class="menu-grid">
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
                  :aria-current="isNavActive(child) ? 'page' : undefined"
                  :class="{ 'nav-dropdown-link--active': isNavActive(child) }"
                  @click="handleDropdownNavigate(navigate, $event)"
                >
                  <span class="menu-symbol"><component :is="menuDetail(child)[0]" :size="18" /></span>
                  <span class="menu-copy">
                    <span>{{ child.name }}</span>
                    <small v-if="menuDetail(child)[1]">{{ menuDetail(child)[1] }}</small>
                  </span>
                </a>
              </RouterLink>
              </div>
            </div>
          </div>

          <RouterLink v-else :to="item.to" custom v-slot="{ href, navigate }">
            <a :href="href" class="nav-link" :class="{ 'nav-link--active': isNavActive(item) }" @click="navigate">
              {{ item.name }}
            </a>
          </RouterLink>
        </template>
      </nav>

      <div class="actions">
        <PulseHeaderEntry />
        <form class="top-search" role="search" @submit.prevent="submitTopSearch">
          <IconSearch :size="16" class="search-glyph" aria-hidden="true" />
          <UInput variant="none"
            ref="topSearchInputRef"
            v-model.trim="searchKeyword"
            class="field-shell" :ui="{ base: 'top-search-input' }"
            type="search"
            autocomplete="off"
            placeholder="搜索全站内容"
            aria-label="搜索全站内容" />
          <kbd v-if="!searchKeyword" class="top-search-kbd" aria-hidden="true">/</kbd>
          <UButton v-if="searchKeyword" type="submit" size="xs" aria-label="搜索" ><IconArrowRight /></UButton>
        </form>
        <RouterLink v-if="!auth.isAuthenticated" class="login-link" :to="authRouteTarget">
          <LogIn :size="16" aria-hidden="true" />登录
        </RouterLink>

        <template v-else>
          <UButton variant="ghost" color="neutral"
            type="button"
            class="notify-toggle"
            :aria-expanded="showNoticePanel"
            @click="toggleNoticePanel"
          >
            通知
            <span v-if="unreadCount" class="notify-count tabular-nums">{{ unreadCount > 99 ? "99+" : unreadCount }}</span>
          </UButton>
          <Transition name="aw-popover">
            <div v-if="showNoticePanel" class="notify-panel">
              <div class="notify-panel-head">
                <strong>站内通知</strong>
                <UButton variant="ghost" color="neutral" v-if="unreadCount > 0" type="button" class="notify-link" @click="markAllNotificationsRead">全部已读</UButton>
              </div>
              <div v-if="loadingNotifications" class="notify-empty">加载中...</div>
              <template v-else>
                <UButton variant="ghost" color="neutral"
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
                </UButton>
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
                    <UButton variant="outline" color="neutral" size="sm" type="button" class="btn btn-mini" @click="closeNotificationDetail">
                      关闭
                    </UButton>
                  </header>
                  <section class="notify-detail-body">
                    <p class="notify-detail-content">
                      {{ selectedNotification.content || "暂无详细内容" }}
                    </p>
                  </section>
                  <footer class="notify-detail-foot">
                    <UButton size="sm"
                      v-if="notificationDetailLink"
                      type="button"
                      class="btn btn-accent btn-mini"
                      @click="navigateFromNotificationDetail"
                    >
                      前往相关页面
                    </UButton>
                  </footer>
                </article>
              </div>
            </Transition>
          </Teleport>
          <UButton variant="ghost" color="neutral"
            type="button"
            class="auth-pill user-trigger"
            :aria-expanded="showUserPanel"
            @click="toggleUserPanel"
          >{{ auth.user?.username }}</UButton>
          <Transition name="aw-popover">
            <div v-if="showUserPanel" class="user-panel">
              <p class="user-name">{{ auth.user?.username || "-" }}</p>
              <p class="user-meta">角色：{{ roleText(auth.user?.role) }}</p>
              <p class="user-meta">学校：{{ auth.user?.school_name || "-" }}</p>
              <p class="user-meta">注册：{{ formatJoinDate(auth.user?.date_joined) }}</p>
              <div class="user-actions">
                <RouterLink class="btn btn-mini" :to="{ name: 'profile' }" @click="closeUserPanel">个人中心</RouterLink>
                <UButton variant="outline" color="neutral" size="sm" type="button" class="btn btn-mini" @click="logout">退出</UButton>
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
      <UButton variant="ghost" color="neutral"
        v-if="showMobileMenu"
        type="button"
        class="mobile-backdrop"
        aria-label="关闭菜单"
        @click="closeMobileMenu"
      ></UButton>
    </Transition>

    <Transition name="aw-sheet">
      <div
        v-if="showMobileMenu"
        class="mobile-panel"
        role="dialog"
        aria-modal="true"
        aria-label="移动端菜单"
      >
        <form class="mobile-search-form" role="search" @submit.prevent="submitTopSearch">
          <span class="mobile-search-label">全站搜索</span>
          <div class="mobile-search-row">
            <UInput variant="none"
              v-model.trim="searchKeyword"
              class="field-shell" :ui="{ base: 'input mobile-search-input' }"
              type="search"
              autocomplete="off"
              placeholder="搜索文章、动态、赛事"
              aria-label="搜索全站内容" />
            <UButton size="sm" type="submit" class="btn btn-mini btn-accent">搜索</UButton>
          </div>
        </form>
        <a class="mobile-link annual-tab" href="/replay/" target="_blank" rel="noopener noreferrer">
          <img src="/replay/trophy.svg" width="17" height="17" alt="" />2026 年度回顾
        </a>
        <template v-for="item in primaryNav" :key="`mobile-${item.key}`">
          <details v-if="item.kind === 'dropdown'" class="mobile-group" :open="isNavActive(item)">
            <summary class="mobile-group-title">{{ item.name }} <ChevronDown :size="16" /></summary>
            <UButton variant="ghost" color="neutral"
              v-for="child in item.children"
              :key="`mobile-${child.key}`"
              type="button"
              class="mobile-link mobile-link--child"
              :class="{ 'mobile-link--active': isNavActive(child) }"
              @click="navigateFromMobileMenu(child.to)"
            >
              <component :is="menuDetail(child)[0]" :size="16" />{{ child.name }}
            </UButton>
          </details>

          <UButton variant="ghost" color="neutral"
            v-else
            type="button"
            :key="`mobile-route-${item.key}`"
            class="mobile-link"
            :class="{ 'mobile-link--active': isNavActive(item) }"
            @click="navigateFromMobileMenu(item.to)"
          >
            {{ item.name }}
          </UButton>
        </template>
        <UButton variant="ghost" color="neutral"
          v-if="auth.isAuthenticated"
          type="button"
          class="mobile-link mobile-link--accent"
          @click="navigateFromMobileMenu({ name: 'profile' })"
        >
          个人中心
        </UButton>
        <UButton variant="ghost" color="neutral"
          v-else
          type="button"
          class="mobile-link mobile-link--accent"
          @click="navigateFromMobileMenu(authRouteTarget)"
        >
          登录 / 注册
        </UButton>
      </div>
    </Transition>
    </header>
  </div>
</template>

<script setup>
import {
  ArrowRight as IconArrowRight, Menu as IconMenu, Search as IconSearch, X as IconX,
  LogIn, ChevronDown, Globe, BookOpen, Trophy, Languages, Terminal, ListChecks, Dumbbell,
  Compass, ShieldCheck, Flag, CalendarDays, Braces, Megaphone, GraduationCap, FileText, Medal,
} from "@lucide/vue";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import api from "../services/api";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";
import { useHeaderNav } from "../composables/useHeaderNav";
import { useOverlayA11y } from "../composables/useOverlayA11y";
import { useSectionNav } from "../composables/useSectionNav";
import SiteLogo from "./SiteLogo.vue";
import PulseHeaderEntry from "./pulse-demo/PulseHeaderEntry.vue";
import { useAuthStore } from "../stores/auth";
import { resolveSafeRedirect } from "../utils/format";
import { sanitizeInternalPath } from "../utils/url";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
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
const searchKeyword = ref("");
const topSearchInputRef = ref(null);
const openDropdownKey = ref("");
const pinnedDropdownKey = ref("");
const suppressDropdownHover = ref(false);
let unreadTimer = null;
let dropdownCloseTimer = null;
let previousDocumentOverflow = "";
let previousBodyOverflow = "";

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
const menuDetails = new Map([
  ["xcpc-sites", [Globe, "查找在线评测和训练平台"]],
  ["xcpc-concepts", [BookOpen, "了解评测方式与竞赛规则"]],
  ["xcpc-contests", [Trophy, "认识各类算法竞赛"]],
  ["xcpc-common-terms", [Languages, "速查比赛术语和缩写"]],
  ["xcpc-tools", [Terminal, "配置编程与调试工具"]],
  ["xcpc-stages", [ListChecks, "按阶段安排学习任务"]],
  ["xcpc-training", [Dumbbell, "掌握刷题与复盘方法"]],
  ["xcpc-preface", [Compass, "从这里开始阅读 Wiki"]],
  ["xcpc-academic-integrity", [ShieldCheck, "了解参赛与引用规范"]],
  ["xcpc-closing", [Flag, "阅读结语与致谢"]],
  ["calendar", [CalendarDays, "查看近期比赛时间"]],
  ["tricks", [Braces, "浏览社区分享的解题技巧"]],
  ["schedule", [Medal, "查看赛程与历年题目"]],
  ["notice", [Megaphone, "阅读赛事通知与更新"]],
  ["practice", [Dumbbell, "选择题目进行训练"]],
  ["school-surveys", [GraduationCap, "了解各高校竞赛情况"]],
]);

function menuDetail(item) {
  return menuDetails.get(item.category || item.queryTab || item.key) || [FileText, ""];
}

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
      const currentTab = route.name === "competition-calendar" ? "calendar" : String(route.query.tab || "calendar");
      return Array.isArray(item.routeNames) && item.routeNames.includes(String(route.name || "")) && currentTab === String(item.queryTab);
    }
    return Array.isArray(item.routeNames) ? item.routeNames.includes(String(route.name || "")) : route.name === item.to?.name;
  }
  return false;
}

function toggleMobileMenu() {
  pinnedDropdownKey.value = "";
  closeDropdowns();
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
  if (!target) return;
  await router.push(target);
}

function closeNoticePanel() {
  showNoticePanel.value = false;
}

function closeUserPanel() {
  showUserPanel.value = false;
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

async function focusFirstLink(key, event) {
  const group = event.currentTarget.closest(".nav-dropdown");
  pinnedDropdownKey.value = "";
  suppressDropdownHover.value = false;
  openDropdown(key);
  await nextTick();
  group.querySelector(".nav-dropdown-link")?.focus();
}

function handleDropdownFocusout(key, event) {
  const nextTarget = event.relatedTarget;
  if (
    nextTarget instanceof Element &&
    nextTarget.closest(`[data-dropdown-key="${String(key || "")}"]`)
  ) {
    return;
  }
  pinnedDropdownKey.value = "";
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
  showUserPanel.value = !showUserPanel.value;
}

async function submitTopSearch() {
  const keyword = searchKeyword.value.trim();
  if (!keyword) return;
  showMobileMenu.value = false;
  pinnedDropdownKey.value = "";
  closeDropdowns();
  closeNoticePanel();
  closeUserPanel();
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
  }
}

let menuScrollLocked = false;
function syncMobileMenuScrollLock(isOpen) {
  if (typeof document === "undefined" || typeof window === "undefined") return;

  const root = document.documentElement;
  const body = document.body;
  const isDrawerLayout = window.matchMedia("(max-width: 1100px)").matches;

  if (isOpen && isDrawerLayout) {
    if (menuScrollLocked) return;
    menuScrollLocked = true;
    previousDocumentOverflow = root.style.overflow;
    previousBodyOverflow = body.style.overflow;
    root.style.overflow = "hidden";
    body.style.overflow = "hidden";
    return;
  }

  if (!menuScrollLocked) return;
  menuScrollLocked = false;
  root.style.overflow = previousDocumentOverflow;
  body.style.overflow = previousBodyOverflow;
}

function handleViewportResize() {
  if (showMobileMenu.value && window.innerWidth > 1100) {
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
    if (openDropdownKey.value && document.activeElement?.closest(".nav-dropdown-panel")) {
      document.activeElement.closest(".nav-dropdown")?.querySelector(".nav-link")?.focus();
    }
    if (showNoticePanel.value || showUserPanel.value || openDropdownKey.value) {
      pinnedDropdownKey.value = "";
      closeDropdowns();
      closeNoticePanel();
      closeUserPanel();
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
  if (topSearchInputRef.value?.inputRef && topSearchInputRef.value?.inputRef.offsetParent !== null) {
    topSearchInputRef.value?.inputRef.focus();
    topSearchInputRef.value?.inputRef.select?.();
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
  --header-height: var(--ui-header-height);
  height: var(--header-height);
}

.topbar {
  --mobile-panel-top: var(--header-height);
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 30;
  background: var(--nav-bg);
  border-bottom: 1px solid var(--ui-border);
  isolation: isolate;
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

.topbar-inner {
  width: 100%;
  height: var(--header-height);
  margin: 0 auto;
  max-width: var(--site-width);
  padding: 0 clamp(14px, 2vw, 28px);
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
  border: 1px solid var(--ui-border);
  border-radius: 9px;
  background: var(--ui-bg-muted);
  padding: 6px 7px;
}

.menu-toggle { align-items:center; justify-content:center; }

.brand {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  font-family: var(--font-display);
  font-weight: 800;
  font-size: clamp(21px, 1.65vw, 26px);
  letter-spacing: -0.04em;
  line-height: 1;
  white-space: nowrap;
  min-width: 0;
  color: var(--ui-text-highlighted);
}

.brand-mark {
  width: 30px;
  height: 30px;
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
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: auto;
  height: 100%;
  min-height: 100%;
  padding: 0 11px;
  font-size: 14px;
  font-weight: 500;
  color: var(--ui-text-muted);
  white-space: nowrap;
  text-align: center;
  transition: color var(--dur-fast, 150ms) ease;
}

.nav-link:hover {
  color: var(--ui-text-highlighted);
}

.nav-link--active {
  color: var(--ui-primary-text);
  font-weight: 500;
}

.nav-link--active::before {
  content: "";
  position: absolute;
  left: 11px;
  right: 11px;
  bottom: 0;
  height: 2px;
  border-radius: 2px 2px 0 0;
  background: var(--ui-primary);
}

.nav-dropdown {
  position:relative;
  display:flex;
  align-items:stretch;
}
.nav-link--dropdown {gap:5px;}
.nav-link--dropdown svg {transition:transform .16s ease;}
.nav-link--dropdown[aria-expanded="true"] {color:var(--ui-primary-text);}
.nav-link--dropdown[aria-expanded="true"] svg {transform:rotate(180deg);}
.nav-dropdown-panel {
  position:absolute;
  top:100%;
  left:-12px;
  padding-top:8px;
  width:514px;
  z-index:34;
  opacity:0;
  visibility:hidden;
  pointer-events:none;
  transform:translateY(-4px);
  transition:opacity .15s ease,transform .15s ease,visibility .15s;
}
.nav-dropdown-panel--open {
  opacity:1;
  visibility:visible;
  pointer-events:auto;
  transform:none;
}
.menu-grid {
  display:grid;
  grid-template-columns:repeat(2,minmax(0,1fr));
  gap:3px 6px;
  padding:8px;
  max-height:calc(100dvh - var(--header-height) - 24px);
  overflow:auto;
  border:1px solid var(--ui-border);
  border-radius:var(--radius-xl);
  background:var(--ui-bg);
  box-shadow:0 14px 35px -12px rgb(15 23 42 / .18),var(--shadow-sm);
}
.nav-dropdown-link {
  display:flex;
  align-items:center;
  gap:12px;
  padding:11px 12px;
  border-radius:var(--radius-lg);
  color:var(--ui-text-highlighted);
  font-size:14px;
  font-weight:600;
  text-align:left;
  white-space:normal;
  overflow-wrap:anywhere;
}
.menu-symbol {
  display:grid;
  place-items:center;
  flex:none;
  width:34px;
  height:34px;
  border-radius:var(--radius-lg);
  background:var(--ui-bg-muted);
  color:var(--ui-text-toned);
  border:1px solid var(--ui-border);
}
.menu-copy {display:grid;gap:3px;min-width:0;}
.menu-copy small {color:var(--ui-text-muted);font-size:12px;font-weight:400;}
.nav-dropdown-link:is(:hover,:focus-visible,.nav-dropdown-link--active) {
  color:var(--ui-primary-text);
  background:var(--ui-color-primary-50);
}
.nav-dropdown-link:is(:hover,:focus-visible,.nav-dropdown-link--active) .menu-symbol {
  color:var(--ui-primary-text);
  background:var(--ui-bg);
  border-color:var(--ui-color-primary-200);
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
  padding: 6px 10px;
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-md);
  background: var(--ui-bg);
  box-shadow: var(--shadow-sm);
}

.top-search:focus-within {
  border-color: var(--ui-primary);
  box-shadow: 0 0 0 3px var(--focus-ring);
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

.top-search :deep(.top-search-input) {
  flex: 1 1 auto;
  min-width: 0;
  border: 0;
  background: transparent;
  font-size: 13px;
  color: var(--ui-text-highlighted);
}

.top-search :deep(.top-search-input)::placeholder {
  color: var(--ui-text-muted);
}

.top-search-kbd {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 5px;
  border: 1px solid var(--ui-border-accented);
  border-radius: var(--radius-sm);
  background: var(--ui-bg-muted);
  color: var(--ui-text-muted);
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
  color: var(--ui-text-inverted);
  font-size: 12px;
  font-weight: 600;
  padding: 6px 12px;
}

.login-link {
  display:inline-flex;
  align-items:center;
  justify-content:center;
  flex:none;
  height:36px;
  gap:7px;
  padding:0 15px;
  border-radius:var(--radius-lg);
  background:var(--ui-primary-text);
  color:var(--ui-text-inverted);
  font-size:14px;
  font-weight:600;
  white-space:nowrap;
  transition:background-color .15s ease;
}
.login-link:hover {background:var(--ui-color-primary-800);}
.login-link:active {background:var(--ui-color-primary-900);}
@media(max-width:620px) {
  .login-link {padding:0 10px;font-size:13px;gap:5px;}
}
@media(max-width:420px) {
  .login-link svg {display:none;}
}

.auth-pill {
  flex: 0 0 auto;
  border: 1px solid transparent;
  border-radius: var(--radius-md);
  background: var(--ui-bg-inverted);
  color: var(--ui-text-inverted);
  box-shadow: var(--shadow-sm);
  padding: 8px 16px;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}

.auth-pill:hover {
  background: var(--ui-color-neutral-800);
  box-shadow: var(--shadow-md);
}

.auth-pill.user-trigger {
  border-color: var(--ui-border);
  background: var(--ui-bg);
  color: var(--ui-text-highlighted);
}

.auth-pill.user-trigger:hover {
  background: var(--ui-bg-muted);
}

.top-search,
.auth-pill,
.notify-toggle,
.menu-toggle {
  transition:
    border-color 0.18s ease,
    background-color 0.18s ease,
    box-shadow 0.18s ease,
    transform 0.18s ease;
}

.auth-pill:hover,
.notify-toggle:hover,
.menu-toggle:hover {
  border-color: var(--ui-border-accented);
  background: var(--ui-bg-muted);
}

.auth-pill:active,
.notify-toggle:active,
.menu-toggle:active {
  transform: scale(0.97);
}

.top-search:focus-within,
.auth-pill:focus-visible,
.notify-toggle:focus-visible,
.menu-toggle:focus-visible {
  border-color: color-mix(in srgb, var(--ui-primary) 58%, var(--ui-border));
  box-shadow:
    0 0 0 3px color-mix(in srgb, var(--ui-primary) 14%, transparent),
    var(--shadow-sm);
  outline: none;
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
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  background: var(--ui-bg);
  color: var(--ui-text-highlighted);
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
  background: var(--ui-primary);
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
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-lg);
  background: var(--ui-bg);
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
  color: var(--ui-primary);
  font-size: 12px;
  cursor: pointer;
}

.notify-item {
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-lg);
  background: var(--ui-bg);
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
  border-color: var(--ui-border-accented);
  background: var(--ui-bg-muted);
}

.notify-item:active {
  transform: scale(0.985);
}

.notify-item--unread {
  border-color: color-mix(in srgb, var(--ui-primary) 35%, transparent);
  background: color-mix(in srgb, var(--ui-primary) 10%, var(--ui-bg));
}

.notify-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ui-text-highlighted);
}

.notify-content {
  font-size: 12px;
  color: var(--ui-text-muted);
}

.notify-time {
  font-size: 11px;
  color: var(--ui-text-muted);
}

.notify-empty {
  font-size: 12px;
  color: var(--ui-text-muted);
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
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-2xl);
  background: var(--ui-bg);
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
  color: var(--ui-text-highlighted);
}

.notify-detail-time {
  font-size: 12px;
  color: var(--ui-text-muted);
}

.notify-detail-body {
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-xl);
  padding: 14px;
  background: var(--ui-bg);
}

.notify-detail-content {
  margin: 0;
  font-size: 14px;
  line-height: 1.72;
  color: var(--ui-text-highlighted);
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
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-lg);
  background: var(--ui-bg);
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
  color: var(--ui-text-muted);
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
  border-top: 1px solid var(--ui-border);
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

.mobile-group-title {
  display:flex;
  align-items:center;
  justify-content:space-between;
  font-size:14px;
  font-weight:600;
  padding:12px 10px;
  cursor:pointer;
  border-radius:var(--radius-lg);
}
.mobile-group-title::-webkit-details-marker {display:none;}
.mobile-group[open] summary {color:var(--ui-primary-text);}
.mobile-group[open] summary svg {transform:rotate(180deg);}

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
  color: var(--ui-text-muted);
}

.mobile-search-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.mobile-search-row button {flex:none;white-space:nowrap;}

.mobile-search-input {
  min-width: 0;
  flex: 1 1 auto;
}

@media (min-width: 1101px) and (max-width: 1520px) {
  .nav-link,
  .mini-topic {
    padding: 0 9px;
    font-size: 13.5px;
  }

  .top-search-kbd {
    display: none;
  }
}

@media (max-width: 1100px) {
  .topbar-shell {
    --header-height: 62px;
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
    align-content:start;
    position: fixed;
    left: 0;
    top: var(--mobile-panel-top);
    width: min(380px, calc(100vw - 56px));
    max-width: calc(100vw - 56px);
    height: calc(100dvh - var(--mobile-panel-top));
    padding: 10px 25px 12px;
    background: var(--ui-bg);
    box-shadow: var(--shadow-sm);
    border-top: 1px solid var(--ui-border);
    border-right: 1px solid var(--ui-border);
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
    background: color-mix(in srgb, var(--ui-bg) 55%, transparent);
    z-index: 33;
  }

  .mobile-link {
    border: 0;
    font-size: 14px;
    color: var(--ui-text-highlighted);
    padding: 12px 10px;
    border-radius: var(--radius-lg);
    background: var(--ui-bg-muted);
    width: 100%;
    text-align: left;
  }

  .mobile-link--child {
    gap:10px;
    padding:10px 16px;
    font-weight:500;
    color:var(--ui-text-toned);
    background:transparent;
  }

  .mobile-link--active {
    color: var(--ui-primary);
    background: color-mix(in srgb, var(--ui-primary) 12%, transparent);
    font-weight: 600;
  }

  .mobile-link--section {
    color: var(--ui-primary);
    padding-top: 4px;
    padding-bottom: 4px;
  }

  .mobile-link--accent {
    color: var(--ui-primary);
    background: color-mix(in srgb, var(--ui-primary) 12%, transparent);
    font-weight: 600;
  }
}

@media (max-width: 620px) {
  .topbar-shell {
    --header-height: 58px;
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

  .notify-detail-head {
    flex-direction: column;
    align-items: flex-start;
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
  .nav-link--dropdown svg,
  .nav-dropdown-panel {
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
@media (min-width: 1101px) and (max-width: 1550px) {
  .top-search { width: 154px; min-width: 115px; }
  .top-search-kbd { display: none; }
}

.brand-wordmark span { color: var(--ui-primary); }
.search-glyph { width: 16px; height: 16px; flex: none; color: var(--ui-text-muted); }

:global(html .topbar .brand) { font-size: 23px; gap: 6px; letter-spacing: -.04em; }
:global(html .topbar .nav-link--active) { box-shadow: inset 0 -2px var(--ui-primary); }
:global(html .topbar .top-search) { border-radius: var(--radius-md); box-shadow: none; }

@media(min-width:1101px){
 .topbar .topbar-inner {grid-template-columns:136px minmax(0,1fr) auto;gap:clamp(20px,2.3vw,36px);}
 .topbar .desktop-nav {gap:clamp(4px,.6vw,10px);}
 .topbar .nav-link {font-size:14px;font-weight:500;}
 .topbar .top-search {width:clamp(170px,15vw,246px);height:36px;background:var(--ui-bg-muted);}
 .topbar .actions {gap:14px;}
 .topbar .auth-pill {border-radius:var(--radius-md);box-shadow:none;background:var(--ui-text-highlighted);color:var(--ui-bg);padding:9px 18px;}
}

.topbar .user-trigger {display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
.topbar .user-trigger:hover,.topbar .auth-pill:hover {background:var(--ui-primary);color:var(--ui-text-inverted);}
.topbar .top-search :deep(input) {width:100%;padding:0;outline:0;box-shadow:none;}
@media (min-width:1101px) and (max-width:1320px) {
  .topbar .topbar-inner {gap:16px;padding-inline:18px;}
  .topbar .desktop-nav {gap:2px;}
  .topbar .nav-link {padding-inline:7px;}
  .topbar .actions {gap:7px;}
  .topbar .top-search {width:150px;}
  .topbar .user-trigger {max-width:98px;}
}
</style>
