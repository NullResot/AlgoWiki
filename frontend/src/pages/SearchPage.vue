<template>
  <section class="search-page">
    <header class="search-head">
      <div>
        <h1>全站搜索</h1>
        <p v-if="!query" class="search-subtitle">
          查文章、竞赛技巧、赛事、文档和动态<span v-if="auth.isManager">，也可以检索管理内容</span>。
        </p>
      </div>
      <form class="search-form" role="search" @submit.prevent="submitSearch">
        <div class="search-input-wrap">
          <input
            ref="searchInputRef"
            id="site-query"
            v-model="searchInput"
            class="input search-input"
            type="text"
            maxlength="120"
            enterkeyhint="search"
            autocomplete="off"
            placeholder="输入关键词、标题或内容 ID"
            aria-label="全站搜索关键词"
          />
          <button
            v-if="searchInput"
            type="button"
            class="search-clear-btn"
            aria-label="清空搜索词"
            @click="clearSearchInput"
          >
            ×
          </button>
        </div>
        <button
          class="btn btn-accent"
          type="submit"
          :disabled="loading || retryIn > 0 || !normalizeQuery(searchInput)"
        >
          {{ loading ? "搜索中…" : retryIn ? retryIn + " 秒" : "搜索" }}
        </button>
      </form>
    </header>

    <SearchCalendarAnswer v-if="direct?.kind === 'calendar'" :answer="direct" />
    <section v-else-if="direct" class="direct-answer" aria-labelledby="direct-title">
      <div>
        <span class="direct-kind">{{ direct.kind === "glossary" ? "竞赛术语" : "站内指引" }}</span>
        <h2 id="direct-title">{{ directTitle }}</h2>
      </div>
      <p>{{ direct.text }}</p>
      <RouterLink :to="direct.url">
        {{ directLabel }}
        <span aria-hidden="true">→</span>
      </RouterLink>
    </section>
    <nav v-else-if="suggestions.length" class="search-intents" aria-label="直接打开常用功能">
      <span>{{ query ? "你可能想去" : "常用功能" }}</span>
      <RouterLink v-for="entry in suggestions" :key="entry.label" :to="entry.to">{{ entry.label }}</RouterLink>
    </nav>
    <section v-if="query && !errorMessage && (!direct || groupsWithHits.length)" class="search-state" aria-live="polite">
      <span v-if="loading && !groupsWithHits.length">正在搜索“{{ query }}”...</span>
      <span v-else-if="loading">正在更新“{{ query }}”的搜索结果...</span>
      <span v-else>{{ resultSummary }}</span>
    </section>

    <nav
      v-if="scopeTabs.length > 1"
      class="scope-tabs"
      aria-label="搜索结果分类"
    >
      <button
        v-for="tab in scopeTabs"
        :key="tab.key"
        type="button"
        class="scope-tab"
        :class="{ 'scope-tab--active': activeScope === tab.key }"
        :aria-pressed="activeScope === tab.key"
        @click="selectScope(tab.key)"
      >
        <span>{{ tab.label }}</span>
        <strong class="tabular-nums">{{ tab.count }}{{ tab.more ? "+" : "" }}</strong>
      </button>
    </nav>

    <section v-if="!query" class="empty-panel">
      <h2>输入关键词后开始搜索</h2>
      <p>试试「VP 是什么意思」「2025 沈阳」或「怎么加入校队」。</p>
    </section>

    <SkeletonBlock
      v-else-if="loading && !groupsWithHits.length"
      :lines="5"
      :line-height="18"
      label="正在检索全站内容"
    />

    <EmptyErrorState
      v-else-if="errorMessage && !loading"
      tone="error"
      title="搜索未完成"
      :description="errorMessage"
      :action-label="retryIn ? '' : '重新搜索'"
      :busy="loading"
      @action="loadSearch"
    />

    <EmptyErrorState
      v-else-if="!loading && !errorMessage && !direct && !groupsWithHits.length"
      title="试试只搜索关键词"
      description="例如把「今年西安赛站的报名通知」改成「西安」，也可以搜术语、学校或算法名。"
      action-label="清空关键词" @action="clearSearchInput"
    />

    <section v-else-if="visibleGroups.length" class="search-results" :class="{ 'is-loading': loading }">
      <article v-for="group in visibleGroups" :key="group.key" class="result-group">
        <header class="result-group-head">
          <div>
            <h2>{{ group.label }}</h2>
            <p class="tabular-nums">
              {{ group.count_is_lower_bound ? `至少 ${group.count}` : `共 ${group.count}` }}
              条结果，当前显示前 {{ group.results.length }} 条。
            </p>
          </div>
        </header>

        <RouterLink
          v-for="item in group.results"
          :key="`${group.key}-${item.type}-${item.id}`"
          class="result-row"
          :to="item.url || '/'"
        >
          <div class="result-main">
            <div class="result-title-line">
              <span class="result-type">{{ resultType(item) }}</span>
              <strong>
                <template
                  v-for="(seg, idx) in highlightSegments(item.title, query)"
                  :key="idx"
                >
                  <mark v-if="seg.match" class="search-mark">{{ seg.text }}</mark>
                  <template v-else>{{ seg.text }}</template>
                </template>
              </strong>
              <span v-if="item.type !== 'competition_calendar'" class="result-id tabular-nums">#{{ item.id }}</span>
            </div>
            <p v-if="item.type === 'competition_calendar'" class="result-calendar tabular-nums">
              北京时间 {{ calendarRange(item.meta) }}
            </p>
            <p v-else-if="item.summary" class="result-summary">
              <template
                v-for="(seg, idx) in highlightSegments(item.summary, query)"
                :key="idx"
              >
                <mark v-if="seg.match" class="search-mark">{{ seg.text }}</mark>
                <template v-else>{{ seg.text }}</template>
              </template>
            </p>
            <div v-if="item.type !== 'competition_calendar'" class="result-meta-line">
              <span v-if="item.location_label && item.type !== 'practice_link'">位置：{{ item.location_label }}</span>
              <span v-if="item.author?.username">作者：{{ item.author.username }}</span>
              <span v-if="item.status_label">{{ item.status_label }}</span>
              <span v-if="formatDate(item.updated_at || item.created_at)">
                {{ item.type === 'practice_link' ? '资料更新于 ' : '' }}{{ formatDate(item.updated_at || item.created_at) }}
              </span>
              <span
                v-for="meta in displayMeta(item)"
                :key="`${item.type}-${item.id}-${meta.label}`"
              >
                {{ meta.label }}：{{ meta.value }}
              </span>
            </div>
          </div>
          <span class="result-arrow" aria-hidden="true">›</span>
        </RouterLink>

        <div v-if="group.next_cursor" class="result-group-more">
          <span v-if="moreErrors[group.key]" role="alert">{{ moreErrors[group.key] }}</span>
          <button
            type="button"
            class="btn btn-sm"
            :disabled="Boolean(loadingMoreGroup) || retryIn > 0"
            @click="loadMoreForGroup(group)"
          >
            {{ loadingMoreGroup === group.key ? "正在加载…" : moreErrors[group.key] ? "重试" : "查看更多结果" }}
          </button>
        </div>
      </article>
    </section>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import EmptyErrorState from "../components/EmptyErrorState.vue";
import SearchCalendarAnswer from "../components/SearchCalendarAnswer.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { calendarRange } from "../utils/contestCalendar";
import { useRequestControllers } from "../composables/useRequestControllers";
import { useCooldown } from "../composables/useCooldown";
import { appendSearchPage, searchProblem, withoutDefinition } from "../utils/searchResults";
import { sanitizeInternalPath } from "../utils/url";
import api, { isRequestCanceled } from "../services/api";
import { useAuthStore } from "../stores/auth";
import { formatDate } from "../utils/format";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";
import { useSectionNav } from "../composables/useSectionNav";
import { wikiSectionRoute, zoneRoute } from "../utils/training";
import { seriesOptions, stageOptions } from "../utils/practiceFilters";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const requests = useRequestControllers();

const searchInputRef = ref(null);
const searchInput = ref("");
const query = ref("");
const groups = ref([]);
const loading = ref(false);
const errorMessage = ref("");
const activeScope = ref("all");
const loadingMoreGroup = ref("");
const pageSize = 8;
const moreErrors = reactive({});
const quickAnswer = ref(null);
const direct = computed(() => {
  const scope = quickAnswer.value?.kind === "calendar" ? "competitions" : "wiki";
  return ["all", scope].includes(activeScope.value) ? quickAnswer.value : null;
});
const directTitle = computed(() => {
  const title = direct.value?.title || "";
  return /^[a-z]{2,5}$/i.test(title) ? title.toUpperCase() : title;
});
const directLabel = computed(() => {
  if (direct.value?.kind === "glossary") return "在「" + direct.value.source + "」中查看原文";
  return {
    "/#support-project": "查看首页 GitHub 支持区",
    "/school-surveys": "查找我的学校",
    "/pulse": "打开今日话题",
    "/profile/learning": "查看我的投稿",
    "/profile/stars": auth.isAuthenticated ? "查看我的收藏" : "查看本机收藏",
    "/bookmarks": auth.isAuthenticated ? "查看我的收藏" : "查看本机收藏",
    "/": "浏览知识库首页",
  }[direct.value?.url] || "查看详情";
});
const searchWait = useCooldown();
const retryIn = computed(() => searchWait.seconds);

function explainSearchFailure(error) {
  searchWait.handleError(error);
  return searchProblem(error.response?.status);
}

const groupsWithHits = computed(() =>
  groups.value.map(group => withoutDefinition(group, quickAnswer.value))
    .filter(group => Number(group.count) > 0 || group.results?.length),
);

const visibleGroups = computed(() => {
  if (activeScope.value === "all") {
    return groupsWithHits.value;
  }
  return groupsWithHits.value.filter((group) => group.key === activeScope.value);
});

const scopeTabs = computed(() => {
  if (!groupsWithHits.value.length) return [];
  return [
    {
      key: "all",
      label: "全部",
      count: groupsWithHits.value.reduce((sum, group) => sum + Number(group.count || 0), 0),
      more: groupsWithHits.value.some(group => group.count_is_lower_bound),
    },
    ...groupsWithHits.value.map((group) => ({
      key: group.key,
      label: group.label,
      count: Number(group.count || 0),
      more: group.count_is_lower_bound,
    })),
  ];
});

const { competitionZoneNav } = useCompetitionZoneNav();
const { sectionNav } = useSectionNav();
const suggestions = computed(() => {
  const section = (name) => wikiSectionRoute(sectionNav.value, name);
  const entries = [
    { label: "新生入门", match: /入门|萌新|新手|怎么学|零基础|第一道题|阶段任务/i, to: { name: "wiki", query: { level: "start" } } },
    { label: "常见术语", match: /术语|缩写|黑话|ACM|WA|TLE|VP/i, to: section("常见术语") },
    { label: "竞赛规则", match: /规则|赛制|罚时|计分|队伍|组队|封榜/, to: section("竞赛概念") },
    { label: "历年赛事", match: /补题|真题|往年|历年|题库|回放|赛站|upsolve/i, to: zoneRoute(competitionZoneNav.value, "practice") },
    { label: "线上赛历", match: /赛历|日历|线上赛|比赛时间|codeforces|atcoder|牛客|洛谷|(?:^|[^a-z])(?:abc|arc|agc|ahc|cf)(?![a-z])/i, to: zoneRoute(competitionZoneNav.value, "calendar") },
    { label: "竞赛技巧", match: /技巧|trick|解法|二分|图论|动态规划/i, to: zoneRoute(competitionZoneNav.value, "tricks") },
    { label: "线下赛程", match: /区域赛|邀请赛|icpc|ccpc|赛站|线下赛/i, to: zoneRoute(competitionZoneNav.value, "schedule") },
    { label: "学习路线", match: /语法|基础|学习路线|训练路线|学算法/, to: section("关于训练") },
    { label: "代码工具", match: /工具|环境|编辑器|ide|vscode/i, to: section("代码工具") },
    { label: "赛事公告", match: /报名|公告|通知|邀请函/, to: zoneRoute(competitionZoneNav.value, "notice") },
    { label: "高校校队调研", match: /学校|高校|校队|保研|经费|问卷|大学/, to: { name: "school-surveys" } },
    { label: "每日讨论", match: /讨论|话题|每日一问/, to: { name: "pulse-discussions" } },
    { label: "今日话题", match: /每日挑战|投票|签到|脉冲/, to: { name: "pulse" } },
    { label: "问题反馈", match: /反馈|工单|建议|报错|bug/i, to: { name: "profile-section", params: { section: "feedback" } }, },
    { label: auth.isAuthenticated ? "我的收藏" : "本机收藏", match: /收藏|书签/, to: { name: "bookmarks" } },
    { label: "赛事投稿", match: /投稿|修正赛事|审核进度/, to: { name: "profile-section", params: { section: "learning" } } },
  ].filter((item) => item.to);
  if (!query.value) return entries.slice(0, 5);
  const matched = entries.filter((item) => item.match.test(query.value));
  return matched.length || loading.value || groupsWithHits.value.length ? matched.slice(0, 4) : entries.slice(0, 4);
});

const resultSummary = computed(() => {
  const scope = scopeTabs.value.find(item => item.key === activeScope.value);
  const total = scope?.count || 0;
  if (!total) return `没有找到“${query.value}”的匹配结果。`;
  if (direct.value) return `另有${scope.more ? "至少" : ""} ${total} 条相关结果`;
  return `${scope.more ? "至少" : ""}找到 ${total} 条与“${query.value}”相关的结果。`;
});

function normalizeQuery(value) {
  return String(value || "").trim();
}

function escapeRegExp(value) {
  return String(value || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function highlightSegments(text, keyword) {
  const raw = String(text || "");
  const needle = normalizeQuery(keyword);
  if (!raw || !needle || needle.length > 48) {
    return [{ text: raw, match: false }];
  }
  const tokens = needle.split(/\s+/).filter(Boolean).slice(0, 4);
  if (!tokens.length) return [{ text: raw, match: false }];
  const pattern = new RegExp(`(${tokens.map(escapeRegExp).join("|")})`, "ig");
  const parts = raw.split(pattern);
  const tokenSet = new Set(tokens.map((t) => t.toLowerCase()));
  return parts
    .filter((part) => part.length > 0)
    .map((part) => ({
      text: part,
      match: tokenSet.has(part.toLowerCase()),
    }));
}

async function clearSearchInput() {
  searchInput.value = "";
  if (route.query.q) await router.replace({ name: "search" });
  await nextTick();
  searchInputRef.value?.focus();
}

async function submitSearch() {
  const nextQuery = normalizeQuery(searchInput.value);
  if (!nextQuery || retryIn.value) return;
  if (nextQuery === query.value && errorMessage.value) return loadSearch();
  await router.push({ name: "search", query: { q: nextQuery } });
}

async function selectScope(key) {
  if (activeScope.value === key) return;
  activeScope.value = key;
  if (!query.value) return;
  await router.replace({
    name: "search",
    query: {
      q: query.value,
      ...(key !== "all" ? { scope: key } : {}),
    },
  });
}

async function loadMoreForGroup(group) {
  if (!group?.next_cursor || !query.value || loadingMoreGroup.value || retryIn.value) return;
  delete moreErrors[group.key];
  loadingMoreGroup.value = group.key;
  const controller = requests.replace("search-more");
  try {
    const { data } = await api.get("/search/", {
      params: { q: query.value, scope: group.key, limit: pageSize, cursor: group.next_cursor },
      signal: controller.signal,
    });
    if (!requests.isCurrent("search-more", controller)) return;
    const updated = appendSearchPage(groups.value.find(item => item.key === group.key), data?.groups?.[0]);
    groups.value = groups.value.map(item => item.key === group.key ? updated : item);
  } catch (error) {
    if (!isRequestCanceled(error) && requests.isCurrent("search-more", controller)) {
      moreErrors[group.key] = explainSearchFailure(error);
    }
  } finally {
    if (requests.release("search-more", controller)) {
      loadingMoreGroup.value = "";
    }
  }
}

async function loadSearch() {
  requests.cancel("search-more");
  loadingMoreGroup.value = "";
  const nextQuery = normalizeQuery(route.query.q);
  if (query.value !== nextQuery) groups.value = [];
  query.value = nextQuery;
  searchInput.value = nextQuery;
  errorMessage.value = "";
  quickAnswer.value = null;
  Object.keys(moreErrors).forEach((key) => delete moreErrors[key]);

  if (!nextQuery || retryIn.value) {
    requests.cancel("search");
    groups.value = [];
    activeScope.value = "all";
    if (nextQuery) errorMessage.value = searchProblem(429);
    loading.value = false;
    return;
  }

  const controller = requests.replace("search");
  loading.value = true;
  try {
    const { data } = await api.get("/search/", {
      params: { q: nextQuery, limit: pageSize },
      signal: controller.signal,
    });
    if (!requests.isCurrent("search", controller)) return;
    groups.value = Array.isArray(data?.groups) ? data.groups : [];
    const answer = data?.quick_answer;
    const url = sanitizeInternalPath(answer?.url);
    if (url && answer?.title && answer.text) quickAnswer.value = { ...answer, url };
    if (quickAnswer.value?.kind === "calendar") {
      quickAnswer.value.events = (Array.isArray(answer.events) ? answer.events : [])
        .map(event => ({ ...event, url: sanitizeInternalPath(event?.url) }))
        .filter(event => event.url && event.title && Number.isSafeInteger(event.id));
    }
    const routeScope = typeof route.query.scope === "string" ? route.query.scope : "all";
    const matched = groupsWithHits.value.some(group => group.key === routeScope);
    activeScope.value = matched ? routeScope : "all";
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("search", controller)) return;
    groups.value = [];
    errorMessage.value = explainSearchFailure(error);
  } finally {
    if (requests.release("search", controller)) {
      loading.value = false;
    }
  }
}

function formatMetaValue(value) {
  if (Array.isArray(value)) {
    return value.filter(Boolean).join("、");
  }
  if (typeof value === "boolean") {
    return value ? "是" : "否";
  }
  if (value === null || value === undefined || value === "") {
    return "";
  }
  if (typeof value === "object") {
    return "";
  }
  return String(value);
}

function metaLabel(key) {
  const labels = {
    category: "分类",
    views: "阅读",
    keywords: "关键词",
    terms: "标签",
    series: "系列",
    year: "年份",
    stage: "阶段",
    event_date: "日期",
    start_time: "开始时间",
    source: "来源",
    role: "角色",
    is_banned: "封禁",
    phone: "手机号",
    featured: "精选",
    likes: "点赞",
    comments: "评论",
    priority: "优先级",
    slug: "标识",
    target_type: "对象",
    target_id: "对象 ID",
    deleted_by: "删除人",
  };
  return labels[key] || key;
}

function resultType(item) {
  if (item.type !== "practice_link") return item.type_label || item.type;
  const series = seriesOptions.find(option => option.key === item.meta?.series)?.name;
  return [item.meta?.year, series, "赛事资料"].filter(Boolean).join(" ");
}

function displayMeta(item) {
  const meta = item?.meta && typeof item.meta === "object" ? item.meta : {};
  if (item.type === "practice_link") {
    const stage = stageOptions.find(option => option.key === meta.stage)?.name;
    return stage && !item.title?.includes(stage) ? [{ label: "赛制", value: stage }] : [];
  }
  return Object.entries(meta)
    .map(([key, value]) => ({
      label: metaLabel(key),
      value: formatMetaValue(value),
    }))
    .filter((entry) => entry.value)
    .slice(0, 4);
}

onMounted(() => {
  if (!normalizeQuery(route.query.q)) {
    nextTick(() => searchInputRef.value?.focus());
  }
});

watch(
  () => route.query.q,
  () => {
    loadSearch();
  },
  { immediate: true },
);
</script>

<style scoped>
.search-intents { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; font-size: 14px; color: var(--muted); }
.search-intents a { color: var(--accent); background: var(--accent-soft); font-weight: 600; padding: 8px 14px; border-radius: 8px; }
.search-intents a:hover { text-decoration: underline; }
.search-page {
  width: min(1120px, calc(100vw - 32px));
  margin: 0 auto;
  padding: clamp(16px, 2vw, 30px) 0 72px;
  display: grid;
  gap: 22px;
}

.direct-answer {
  display: grid;
  gap: 10px;
  padding: 20px 24px;
  border: 1px solid var(--hairline);
  border-left: 4px solid var(--accent);
  border-radius: var(--radius-md);
  background: var(--surface);
  overflow-wrap: anywhere;
}
.direct-answer > div { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
.direct-answer h2 { margin: 0; font-size: clamp(21px, 2.6vw, 28px); color: var(--text-strong); }
.direct-kind { background: var(--accent-soft); color: var(--accent); border-radius: 5px; padding: 4px 8px; font-size: 13px; font-weight: 650; }
.direct-answer p { margin: 0; font-size: 16px; line-height: 1.75; color: var(--text); }
.direct-answer a { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; justify-self: start; color: var(--accent); font-weight: 650; font-size: 14px; text-decoration: underline; text-underline-offset: 3px; }

.search-head {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(320px, 460px);
  align-items: end;
  gap: 24px;
}

.search-kicker {
  margin: 0 0 8px;
  color: var(--accent);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.search-head h1 {
  margin: 0;
  color: var(--text-strong);
  font-family: var(--font-display);
  font-size: clamp(30px, 3.4vw, 40px);
  line-height: 1;
}

.search-subtitle {
  max-width: 680px;
  margin: 12px 0 0;
  color: var(--text-soft);
  font-size: 15px;
  line-height: 1.8;
}

.search-form {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 10px;
  align-items: center;
}

.search-input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.search-input {
  width: 100%;
  padding-right: 36px;
}

.search-clear-btn {
  position: absolute;
  right: 8px;
  width: 24px;
  height: 24px;
  border: 0;
  border-radius: 999px;
  background: color-mix(in srgb, var(--text-quiet) 14%, transparent);
  color: var(--text-soft);
  font-size: 16px;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.search-clear-btn:hover {
  background: color-mix(in srgb, var(--text-quiet) 24%, transparent);
  color: var(--text-strong);
}

.search-clear-btn:active {
  transform: scale(0.92);
}

.search-state {
  color: var(--text-soft);
  font-size: 14px;
}

.scope-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.scope-tab {
  border: 1px solid var(--hairline);
  border-radius: 999px;
  background: var(--surface-soft);
  color: var(--text-soft);
  padding: 8px 12px;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  cursor: pointer;
  transition:
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.scope-tab:hover {
  border-color: color-mix(in srgb, var(--accent) 26%, var(--hairline));
  color: var(--text-strong);
}

.scope-tab:active {
  transform: scale(0.97);
}

.scope-tab strong {
  color: var(--text-strong);
  font-size: 12px;
}

.scope-tab--active {
  color: var(--accent);
  border-color: color-mix(in srgb, var(--accent) 36%, var(--hairline));
  background: color-mix(in srgb, var(--accent) 10%, var(--surface-strong));
}

.scope-tab--active strong {
  color: var(--accent);
}

.empty-panel {
  border: 1px dashed var(--hairline-strong);
  border-radius: 16px;
  padding: 28px;
  background: color-mix(in srgb, var(--surface-soft) 82%, transparent);
}

.empty-panel h2 {
  margin: 0 0 8px;
  color: var(--text-strong);
  font-size: 20px;
}

.empty-panel p {
  margin: 0;
  color: var(--text-soft);
  line-height: 1.7;
}

.search-results {
  display: grid;
  gap: 28px;
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.search-results.is-loading {
  opacity: 0.56;
  pointer-events: none;
}

.search-mark {
  background: color-mix(in srgb, var(--accent) 18%, transparent);
  color: var(--accent);
  border-radius: 4px;
  padding: 0 3px;
  font-weight: 700;
}

.result-group-more {
  display: flex;
  justify-content: flex-start;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding-top: 4px;
}

.result-group {
  display: grid;
  gap: 10px;
}

.result-group-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--hairline);
}

.result-group-head h2 {
  margin: 0;
  color: var(--text-strong);
  font-size: 21px;
}

.result-group-head p {
  margin: 5px 0 0;
  color: var(--text-quiet);
  font-size: 13px;
}

.result-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 16px;
  align-items: center;
  border: 1px solid var(--hairline);
  border-radius: 14px;
  padding: 15px 16px;
  background: var(--surface-strong);
  color: inherit;
  text-decoration: none;
  transition:
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-fast, 150ms) var(--ease-out, ease),
    box-shadow var(--dur-fast, 150ms) var(--ease-standard, ease);
}

@media (hover: hover) {
  .result-row:hover {
    transform: translate3d(0, -1px, 0);
    border-color: color-mix(in srgb, var(--accent) 28%, var(--hairline));
    box-shadow: var(--shadow-sm);
  }

  .result-row:hover .result-arrow {
    transform: translate3d(3px, 0, 0);
  }
}

.result-main {
  min-width: 0;
  display: grid;
  gap: 7px;
}

.result-title-line {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.result-title-line strong {
  color: var(--text-strong);
  font-size: 16px;
  line-height: 1.5;
}

.result-type {
  border-radius: 999px;
  background: var(--pill-bg);
  color: var(--pill-text);
  font-size: 12px;
  font-weight: 700;
  padding: 4px 8px;
}

.result-id {
  color: var(--text-quiet);
  font-size: 12px;
}

.result-calendar { margin: 4px 0 0; color: var(--accent); font-weight: 650; }
.result-summary {
  margin: 0;
  color: var(--text-soft);
  font-size: 14px;
  line-height: 1.7;
}

.result-meta-line {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 12px;
  color: var(--text-quiet);
  font-size: 12px;
}

.result-arrow {
  width: 28px;
  height: 28px;
  border-radius: 999px;
  display: inline-grid;
  place-items: center;
  color: var(--accent);
  background: color-mix(in srgb, var(--accent) 10%, transparent);
  font-size: 22px;
  line-height: 1;
  transition: transform var(--dur-fast, 150ms) var(--ease-out, ease);
}

@media (max-width: 860px) {
  .search-page {
    width: min(100%, calc(100vw - 24px));
    padding-top: 14px;
    gap: 16px;
  }

  .search-head {
    grid-template-columns: 1fr;
    align-items: start;
    gap: 15px;
  }

  .search-head h1 { font-size: 25px; }
  .search-form { gap: 8px; }
  .search-form .input { min-width: 0; font-size: 16px; }
  .search-form .input, .search-form button[type="submit"] { min-height: 44px; }
  .direct-answer { padding: 15px 14px 10px; gap: 7px; }
  .direct-answer a { min-height: 42px; }

  .result-row {
    grid-template-columns: 1fr;
  }

  .result-arrow {
    display: none;
  }
}
</style>
