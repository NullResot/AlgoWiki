<template>
  <section class="competition-zone">
    <nav class="zone-tabs" aria-label="赛事资料栏目">
      <RouterLink
        v-for="section in resolvedZoneSections" :key="section.key"
        :to="{ name: 'competitions', query: { tab: section.key } }"
        custom v-slot="{ href, navigate }"
      >
        <a :href="href" :aria-current="section.key === activeTab ? 'page' : null" @click="navigate">{{ sectionTitle(section) }}</a>
      </RouterLink>
    </nav>
    <header v-if="activeBuiltinView !== 'notice' || route.query.notice === undefined" class="zone-header">
      <h1>{{ sectionTitle(activeSection) || "赛事资料" }}</h1>
      <p v-if="activeSectionDescription" class="zone-description">{{ activeSectionDescription }}</p>
    </header>

    <section v-if="activeBuiltinView === 'schedule'" class="zone-block">
      <section class="schedule-filter-card" aria-label="筛选线下赛程">
        <div class="schedule-filter-row">
          <input v-model.trim="scheduleSearchKeyword" class="input schedule-search-input" type="search"
            aria-label="查找线下赛程" placeholder="搜比赛名称、地点、群号或公告" maxlength="120" />
          <select v-model="activeScheduleYear" class="select" aria-label="举办年份">
            <option :value="FILTER_ALL">全部年份</option>
            <option v-for="year in scheduleYears" :key="year" :value="year">{{ year }} 年</option>
          </select>
          <select v-model="activeScheduleCategory" class="select" aria-label="比赛类型">
            <option :value="FILTER_ALL">全部类型</option>
            <option v-for="category in scheduleCategoryOptions" :key="category" :value="category">{{ category }}</option>
          </select>
          <select v-model="activeScheduleLocation" class="select" aria-label="比赛地点">
            <option :value="FILTER_ALL">全部地点</option>
            <option v-for="place in scheduleLocationOptions" :key="place" :value="place">{{ place }}</option>
          </select>
          <select v-model="activeScheduleStatus" class="select" aria-label="比赛状态">
            <option :value="FILTER_ALL">全部状态</option>
            <option value="upcoming">未结束</option>
            <option value="past">已结束</option>
          </select>
        </div>
        <div class="schedule-filter-actions">
          <strong class="tabular-nums" role="status">{{ scheduleFilterSummary }}</strong>
          <button v-if="hasActiveScheduleFilters" class="schedule-text-btn" type="button" @click="resetScheduleFilters">重置筛选</button>
          <button type="button" class="schedule-text-btn" :disabled="loadingSchedules" @click="loadSchedules">
            {{ loadingSchedules ? "刷新中…" : "刷新" }}
          </button>
          <button
            v-if="canSubmitCompetition" type="button" class="btn btn-accent btn-sm" @click="toggleScheduleEditor"
          >
            {{ showScheduleEditor || editingScheduleId ? "收起表单" : canManageCompetition ? "新增赛程" : "提交赛程" }}
          </button>
        </div>
      </section>

      <Transition name="aw-collapse">
        <section v-if="canSubmitCompetition && (showScheduleEditor || editingScheduleId)" ref="scheduleEditorRef" class="editor-card">
          <div class="editor-card-head">
            <h2>{{ editingScheduleId ? "修改赛程" : canManageCompetition ? "新增赛程" : "提交赛程" }}</h2>
            <button type="button" class="btn btn-mini" :disabled="savingSchedule" @click="closeScheduleEditor">收起</button>
          </div>
          <form class="editor-form" @submit.prevent="submitSchedule">
            <div class="form-grid form-grid--schedule">
              <label class="field-stack">
                <span class="field-label">开始日期 *</span>
                <input v-model="scheduleForm.event_date" class="input" type="date" required />
              </label>
              <label class="field-stack">
                <span class="field-label">结束日期</span>
                <input v-model="scheduleForm.end_date" class="input" type="date" />
              </label>
              <label class="field-stack">
                <span class="field-label">具体时段（选填）</span>
                <input v-model.trim="scheduleForm.competition_time_range" class="input" placeholder="例如 09:00-14:00" />
              </label>
              <label class="field-stack">
                <span class="field-label">比赛名称 *</span>
                <input v-model.trim="scheduleForm.competition_type" class="input" placeholder="例如 ICPC 沈阳站" required />
              </label>
              <label class="field-stack">
                <span class="field-label">举办地点 *</span>
                <input v-model.trim="scheduleForm.location" class="input" placeholder="城市或承办高校" required />
              </label>
              <label class="field-stack">
                <span class="field-label">QQ 群或链接</span>
                <input v-model.trim="scheduleForm.qq_group" class="input" placeholder="群号或 https://..." />
              </label>
              <label class="field-stack form-span">
                <span class="field-label">关联赛事公告</span>
                <select v-model="scheduleForm.announcement" class="select">
                  <option value="">不关联公告</option>
                  <option v-for="item in noticeOptions" :key="item.id" :value="String(item.id)">
                    {{ item.title }}
                  </option>
                </select>
              </label>
            </div>
            <div class="action-row">
              <button type="submit" class="btn btn-accent" :disabled="savingSchedule">
                {{ savingSchedule ? "提交中..." : editingScheduleId ? "保存修改" : canManageCompetition ? "新增记录" : "提交审核" }}
              </button>
              <button v-if="editingScheduleId" type="button" class="btn" :disabled="savingSchedule" @click="closeScheduleEditor">
                取消修改
              </button>
            </div>
          </form>
        </section>
      </Transition>

      <SkeletonBlock v-if="loadingSchedules && !scheduleRows.length" :lines="5" :line-height="18" label="正在加载线下赛程" />
      <EmptyErrorState
        v-else-if="schedulesError && !scheduleRows.length"
        tone="error"
        title="线下赛程加载失败"
        :description="schedulesError"
        action-label="重新加载"
        :busy="loadingSchedules"
        @action="loadSchedules"
      />
      <EmptyErrorState
        v-else-if="!allScheduleRows.length"
        title="暂无已收录的赛程"
        description="可以稍后刷新或查看赛事公告。"
      />
      <EmptyErrorState
        v-else-if="!filteredScheduleRows.length"
        title="没有符合条件的赛程"
        description="试试放宽类型、地点或状态筛选条件。"
        action-label="重置筛选"
        @action="resetScheduleFilters"
      />
      <ol v-else class="schedule-list" aria-label="线下赛程列表" :aria-busy="loadingSchedules">
        <li v-for="row in filteredScheduleRows" :id="scheduleRowId(row)" :key="row.id"
          :class="{ 'schedule-row--focused': row.id === focusedScheduleId }" tabindex="-1">
          <div class="schedule-info">
            <h2>{{ row.competition_type || "比赛名称待补充" }}</h2>
            <div class="schedule-tags">
              <span :class="{ 'is-upcoming': !row.is_past }">{{ row.is_past ? "已结束" : "未结束" }}</span>
              <span v-for="label in inferScheduleCategories(row)" :key="label">{{ label }}</span>
            </div>
          </div>
          <div class="schedule-details">
            <div class="schedule-period">
              <span>日期</span>
              <strong class="tabular-nums">{{ formatDateRange(row.event_date, row.end_date) }}</strong>
            </div>
            <div v-if="row.competition_time_range"><span>时段</span>{{ row.competition_time_range }}</div>
            <div><span>地点</span>{{ row.location || "待公布" }}</div>
          </div>
          <div class="schedule-references">
            <CopyPublicLink v-if="row.status === 'approved'" :path="contestPath('schedule', row)"
              :label="'复制链接，' + row.competition_type" />
            <a v-if="getScheduleContactHref(row.qq_group)" :href="getScheduleContactHref(row.qq_group)"
              target="_blank" rel="noopener noreferrer" :aria-label="'联系信息，' + row.competition_type + '（外部链接）'">
              联系信息 <span aria-hidden="true">↗</span>
            </a>
            <span v-else-if="row.qq_group">QQ群 {{ row.qq_group }}</span>
            <button v-if="row.announcement" class="schedule-text-btn" type="button"
              :title="row.announcement_title || '查看公告'" :aria-label="'查看公告，' + (row.announcement_title || row.competition_type)"
              @click="openNoticeFromSchedule(row)">
              查看公告 <span aria-hidden="true">→</span>
            </button>
            <span v-if="!row.qq_group && !row.announcement" class="meta">暂无关联公告或联系方式</span>
          </div>
          <div v-if="canManageCompetition" class="table-actions">
            <button type="button" class="btn btn-mini" :disabled="removingScheduleId === row.id" @click="startEditSchedule(row)">编辑</button>
            <button type="button" class="btn btn-mini btn-danger" :disabled="removingScheduleId === row.id" @click="removeSchedule(row)">
              {{ removingScheduleId === row.id ? "删除中…" : "删除" }}
            </button>
          </div>
        </li>
      </ol>
      <p class="zone-resource">需要赛站群聊或榜单？<a href="https://acmer.info/" rel="noopener noreferrer" target="_blank">查看 ACMer.info ↗</a></p>
      <div class="zone-contributors">
        <ContributorsPanel
          :contributors="schedulePageContributors"
          title="本页录入者"
          creator-badge-text="录入者"
          empty-text="当前页面暂无录入者"
        />
      </div>
    </section>

    <CompetitionNotices v-else-if="activeBuiltinView === 'notice'" :tab="activeTab"
      :read-index="readNoticeIndex" @changed="invalidateNoticeData" />
    <CompetitionPracticePanel v-else-if="activeBuiltinView === 'practice'" />
    <CompetitionCalendarPage v-else-if="activeBuiltinView === 'calendar'" />
    <ExtraPage v-else-if="activeBuiltinView === 'tricks'" slug="tricks" />
    <ExtraPage v-else-if="activeCustomPageSlug" :slug="activeCustomPageSlug" />
    <EmptyErrorState
      v-else-if="zoneReady"
      title="这个栏目已调整或暂未开放"
      description="请从上方选择可用栏目，或回到首页查找资料。"
      action-label="返回首页"
      @action="router.push({ name: 'home' })"
    />
    <SkeletonBlock v-else :lines="4" label="正在加载比赛栏目" />
  </section>
</template>

<script setup>
import { computed, defineAsyncComponent, nextTick, onMounted, reactive, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import { resolveZoneTab, sectionTitle } from "../utils/training";
import ContributorsPanel from "../components/ContributorsPanel.vue";
import EmptyErrorState from "../components/EmptyErrorState.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { useRequestControllers } from "../composables/useRequestControllers";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";
import api, { isRequestCanceled } from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { aggregateCreatorContributors } from "../utils/contributors";
import { extractApiError } from "../utils/format";
import { safeScrollIntoView } from "../utils/motion";
import { sortScheduleRows } from "../utils/scheduleSort";
import CopyPublicLink from "../components/CopyPublicLink.vue";
import { contestPath } from "../utils/publicLinks";
import { sanitizeHref } from "../utils/url";

const CompetitionPracticePanel = defineAsyncComponent(() => import("../components/CompetitionPracticePanel.vue"));
const CompetitionCalendarPage = defineAsyncComponent(() => import("./CompetitionCalendarPage.vue"));
const ExtraPage = defineAsyncComponent(() => import("./ExtraPage.vue"));
const CompetitionNotices = defineAsyncComponent(() => import("../components/CompetitionNotices.vue"));

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const ui = useUiStore();
const requests = useRequestControllers();
const { competitionZoneNav, loadCompetitionZoneNav } = useCompetitionZoneNav();

const FILTER_ALL = "all";
const resolvedZoneSections = competitionZoneNav;
const activeTab = ref("calendar");
const zoneReady = ref(false);
const canManageCompetition = computed(() => auth.isSchoolOrHigher);
const canSubmitCompetition = computed(() => auth.isAuthenticated);
const activeSection = computed(() => resolvedZoneSections.value.find((item) => item.key === activeTab.value) || null);
const activeBuiltinView = computed(() => (activeSection.value?.target_type === "builtin" ? String(activeSection.value.builtin_view || "").trim() : ""));
const activeCustomPageSlug = computed(() => (activeSection.value?.target_type === "page" ? String(activeSection.value.page_slug || "").trim() : ""));
const activeSectionDescription = computed(() => ({
  calendar: "按平台查找线上比赛，时间均为北京时间。",
  tricks: "按关键词或算法分类找思路。打开卡片查看完整讲解和例题。",
  schedule: "查找 ICPC、CCPC 等赛站的时间、地点和报名公告。",
  notice: "按赛事查找邀请函、报名条件与重要通知。",
  practice: "按年份和赛站查阅赛事信息、原始资料与外部链接。",
})[activeBuiltinView.value] || "");

const scheduleYears = ref([new Date().getFullYear()]);
const activeScheduleYear = ref(FILTER_ALL);
const allScheduleRows = ref([]);
const scheduleRows = computed(() => allScheduleRows.value.filter(
  (row) => activeScheduleYear.value === FILTER_ALL || Number(String(row.event_date).slice(0, 4)) === Number(activeScheduleYear.value)
));
const noticeOptions = ref([]);
const loadingSchedules = ref(false);
const schedulesError = ref("");
const savingSchedule = ref(false);
const removingScheduleId = ref(null);
const showScheduleEditor = ref(false);
const scheduleInitialized = ref(false);
const editingScheduleId = ref(null);
const focusedScheduleId = ref(null);
const scheduleEditorRef = ref(null);
const initialScheduleAnnouncementId = ref(null);
const scheduleForm = reactive({ event_date: "", end_date: "", competition_time_range: "", competition_type: "", location: "", qq_group: "", announcement: "" });
const scheduleSearchKeyword = ref("");
const activeScheduleCategory = ref(FILTER_ALL);
const activeScheduleLocation = ref(FILTER_ALL);
const activeScheduleStatus = ref(FILTER_ALL);
const hasActiveScheduleFilters = computed(() =>
  Boolean(
    activeScheduleYear.value !== FILTER_ALL ||
    scheduleSearchKeyword.value.trim() ||
    activeScheduleCategory.value !== FILTER_ALL ||
    activeScheduleLocation.value !== FILTER_ALL ||
    activeScheduleStatus.value !== FILTER_ALL,
  ),
);

const schedulePageContributors = computed(() =>
  aggregateCreatorContributors(allScheduleRows.value, { userKey: "created_by" }),
);
const scheduleCategoryOptions = computed(() => {
  const categories = new Set();
  for (const row of allScheduleRows.value) {
    for (const category of inferScheduleCategories(row)) categories.add(category);
  }
  return [...categories].sort((a, b) => a.localeCompare(b, "zh-CN"));
});
const scheduleLocationOptions = computed(() => {
  const locations = new Set(
    allScheduleRows.value
      .map((row) => String(row.location || "").trim())
      .filter(Boolean),
  );
  return [...locations].sort((a, b) => a.localeCompare(b, "zh-CN"));
});
const filteredScheduleRows = computed(() => {
  const terms = scheduleSearchKeyword.value.normalize("NFKC").trim().toLowerCase().split(/\s+/).filter(Boolean);
  const filtered = scheduleRows.value.filter((row) => {
    const searchableText = [
      row.competition_type,
      row.location,
      row.qq_group,
      row.announcement_title,
      row.competition_time_range,
      row.event_date,
      row.end_date,
    ]
      .filter(Boolean)
      .join(" ")
      .normalize("NFKC")
      .toLowerCase();
    if (!terms.every(term => searchableText.includes(term))) return false;
    if (activeScheduleCategory.value !== FILTER_ALL && !inferScheduleCategories(row).includes(activeScheduleCategory.value)) return false;
    if (activeScheduleLocation.value !== FILTER_ALL && String(row.location || "").trim() !== activeScheduleLocation.value) return false;
    if (activeScheduleStatus.value === "past" && !row.is_past) return false;
    if (activeScheduleStatus.value === "upcoming" && row.is_past) return false;
    return true;
  });
  return sortScheduleRows(filtered);
});
const scheduleFilterSummary = computed(() => {
  if (loadingSchedules.value && !allScheduleRows.value.length) return "正在加载…";
  if (schedulesError.value && !allScheduleRows.value.length) return "加载失败";
  const count = filteredScheduleRows.value.length;
  return hasActiveScheduleFilters.value ? `筛选出 ${count} 场` : `共 ${count} 场比赛`;
});
function normalizeZoneTab(value) {
  return resolveZoneTab(resolvedZoneSections.value, value, route.query);
}
function normalizePositiveId(value) {
  const normalized = Number.parseInt(String(value || "").trim(), 10);
  return Number.isInteger(normalized) && normalized > 0 ? normalized : null;
}
function findSectionKeyByBuiltinView(builtinView, fallbackKey = "calendar") {
  return resolvedZoneSections.value.find((item) => item.target_type === "builtin" && item.builtin_view === builtinView)?.key || fallbackKey;
}
function syncZoneTabToRoute(tab) {
  if (!tab) return;
  const normalized = normalizeZoneTab(tab);
  const nextQuery = { ...route.query, tab: normalized };
  if (normalized !== findSectionKeyByBuiltinView("notice", "notice")) delete nextQuery.notice;
  delete nextQuery.question;
  if (
    String(route.query.tab || "").trim() === String(nextQuery.tab || "").trim() &&
    String(route.query.notice || "").trim() === String(nextQuery.notice || "").trim()
  ) {
    return;
  }
  router.replace({ name: "competitions", query: nextQuery }).catch(() => {});
}
function extractRows(data) {
  if (Array.isArray(data)) return data;
  return Array.isArray(data?.results) ? data.results : [];
}
function nextPageFromUrl(url) {
  if (!url) return null;
  try {
    const parsed = new URL(url, window.location.origin);
    const page = Number(parsed.searchParams.get("page"));
    return Number.isFinite(page) && page > 0 ? page : null;
  } catch {
    return null;
  }
}
async function fetchAll(path, params = {}, signal) {
  const rows = [];
  let page = 1;
  while (page) {
    const { data } = await api.get(path, { params: { ...params, page }, signal });
    rows.push(...extractRows(data));
    page = Array.isArray(data) ? null : nextPageFromUrl(data?.next);
  }
  return rows;
}
function formatDate(value) {
  if (!value) return "-";
  return String(value).slice(0, 10);
}
function formatDateRange(startValue, endValue) {
  const start = formatDate(startValue);
  const end = formatDate(endValue || startValue);
  if (start === end) return start;
  return start + " 至 " + (start.slice(0, 4) === end.slice(0, 4) ? end.slice(5) : end);
}
function inferScheduleCategories(row) {
  const text = `${row?.competition_type || ""} ${row?.announcement_title || ""}`.toLowerCase();
  const rules = [
    ["ICPC", /\bicpc\b/i],
    ["CCPC", /\bccpc\b/i],
    ["蓝桥杯", /蓝桥杯/],
    ["天梯赛", /天梯赛/],
    ["区域赛", /区域赛/],
    ["邀请赛", /邀请赛/],
    ["省赛", /省赛/],
    ["国赛", /国赛|全国/],
    ["网络赛", /网络赛/],
  ];
  return rules.filter(([, pattern]) => pattern.test(text)).map(([label]) => label);
}
function getScheduleContactHref(value) {
  const raw = String(value || "").trim();
  if (!raw) return "";
  if (/^https?:\/\//i.test(raw)) return sanitizeHref(raw, { allowRelative: false });
  if (/^www\./i.test(raw)) return sanitizeHref(`https://${raw}`, { allowRelative: false });
  return "";
}
function normalizeDateInputValue(value) { return value ? String(value).slice(0, 10) : ""; }
function resetScheduleFilters() {
  activeScheduleYear.value = FILTER_ALL;
  scheduleSearchKeyword.value = "";
  activeScheduleCategory.value = FILTER_ALL;
  activeScheduleLocation.value = FILTER_ALL;
  activeScheduleStatus.value = FILTER_ALL;
}

function scheduleRowId(row) {
  return row?.id ? `schedule-row-${row.id}` : undefined;
}

async function applyRouteScheduleQuery(rawScheduleId) {
  const scheduleId = normalizePositiveId(rawScheduleId);
  focusedScheduleId.value = scheduleId;
  if (!scheduleId) return;

  const existing = allScheduleRows.value.find((item) => Number(item.id) === scheduleId)
    || scheduleRows.value.find((item) => Number(item.id) === scheduleId);
  let target = existing || null;
  if (!target) {
    try {
      const { data } = await api.get(`/competition-schedules/${scheduleId}/`);
      target = data?.id ? data : null;
    } catch {
      target = null;
    }
  }
  if (!target) return;

  if (activeBuiltinView.value === "schedule" && focusedScheduleId.value === scheduleId) {
    if (target.competition_type) document.title = target.competition_type + " · AlgoWiki";
    resetScheduleFilters();
    const year = Number(String(target.event_date || "").slice(0, 4));
    if (year) activeScheduleYear.value = year;
    await nextTick();
    const element = document.getElementById(scheduleRowId(target));
    element?.focus({ preventScroll: true });
    safeScrollIntoView(element, {
      behavior: "smooth",
      block: "center",
    });
  }
}

function toggleScheduleEditor() {
  if (showScheduleEditor.value || editingScheduleId.value) {
    closeScheduleEditor();
    return;
  }
  showScheduleEditor.value = true;
}

function closeScheduleEditor() {
  resetScheduleForm();
  showScheduleEditor.value = false;
}

function resetScheduleForm() {
  editingScheduleId.value = null;
  initialScheduleAnnouncementId.value = null;
  scheduleForm.event_date = "";
  scheduleForm.end_date = "";
  scheduleForm.competition_time_range = "";
  scheduleForm.competition_type = "";
  scheduleForm.location = "";
  scheduleForm.qq_group = "";
  scheduleForm.announcement = "";
}
async function loadSchedules() {
  const controller = requests.replace("schedules");
  loadingSchedules.value = true;
  schedulesError.value = "";
  try {
    const rows = await fetchAll("/competition-schedules/", {}, controller.signal);
    if (!requests.isCurrent("schedules", controller)) return;
    allScheduleRows.value = rows;
    const years = rows.map((item) => Number(String(item.event_date || "").slice(0, 4))).filter(Boolean);
    scheduleYears.value = [...new Set(years)].sort((a, b) => b - a);
    if (!scheduleYears.value.length) scheduleYears.value = [new Date().getFullYear()];
    if (!scheduleYears.value.includes(Number(activeScheduleYear.value))) activeScheduleYear.value = FILTER_ALL;
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("schedules", controller)) return;
    schedulesError.value = extractApiError(error, "线下赛程加载失败");
    ui.error(schedulesError.value);
  } finally {
    if (requests.release("schedules", controller)) loadingSchedules.value = false;
  }
}

function startEditSchedule(row) {
  editingScheduleId.value = row.id;
  showScheduleEditor.value = true;
  initialScheduleAnnouncementId.value = row.announcement ? Number(row.announcement) : null;
  scheduleForm.event_date = normalizeDateInputValue(row.event_date);
  scheduleForm.end_date = normalizeDateInputValue(row.end_date || row.event_date);
  scheduleForm.competition_time_range = row.competition_time_range || "";
  scheduleForm.competition_type = row.competition_type || "";
  scheduleForm.location = row.location || "";
  scheduleForm.qq_group = row.qq_group || "";
  scheduleForm.announcement = row.announcement ? String(row.announcement) : "";
  nextTick(() => safeScrollIntoView(scheduleEditorRef.value, { behavior: "smooth", block: "start" }));
}
async function submitSchedule() {
  if (!canSubmitCompetition.value) return;
  const eventDate = normalizeDateInputValue(scheduleForm.event_date);
  const endDate = normalizeDateInputValue(scheduleForm.end_date || scheduleForm.event_date);
  if (!eventDate || !String(scheduleForm.competition_type || "").trim() || !String(scheduleForm.location || "").trim()) {
    ui.info("请完整填写日期、比赛名称和地点。");
    return;
  }
  if (endDate && endDate < eventDate) {
    ui.info("结束日期不能早于开始日期");
    return;
  }
  const payload = {
    event_date: eventDate,
    end_date: endDate || eventDate,
    competition_time_range: String(scheduleForm.competition_time_range || "").trim(),
    competition_type: String(scheduleForm.competition_type || "").trim(),
    location: String(scheduleForm.location || "").trim(),
    qq_group: String(scheduleForm.qq_group || "").trim(),
    announcement: scheduleForm.announcement ? Number(scheduleForm.announcement) : null,
  };
  savingSchedule.value = true;
  try {
    if (editingScheduleId.value) await api.patch(`/competition-schedules/${editingScheduleId.value}/`, payload);
    else {
      const { data } = await api.post("/competition-schedules/", payload);
      ui.success(data?.status === "pending" ? "赛程已提交，等待管理员审核" : "已新增赛程");
    }
    if (editingScheduleId.value) ui.success("赛程已更新");
    closeScheduleEditor();
    await loadSchedules();
  } catch (error) {
    ui.error(extractApiError(error, "提交赛程失败"));
  } finally {
    savingSchedule.value = false;
  }
}

async function removeSchedule(row) {
  if (!canManageCompetition.value || removingScheduleId.value === row.id) return;
  const confirmed = await ui.confirm({
    title: "删除赛程记录",
    message: `确认删除“${row.competition_type || "这条赛程"}”吗？此操作不可撤销。`,
    confirmText: "确认删除",
    cancelText: "保留",
    tone: "danger",
  });
  if (!confirmed) return;

  removingScheduleId.value = row.id;
  try {
    await api.delete(`/competition-schedules/${row.id}/`);
    ui.success("赛事记录已删除");
    if (editingScheduleId.value === row.id) closeScheduleEditor();
    await loadSchedules();
  } catch (error) {
    ui.error(extractApiError(error, "赛事记录删除失败"));
  } finally {
    removingScheduleId.value = null;
  }
}
function readNoticeIndex(signal, order) {
  return fetchAll("/competition-notices/", {
    view: "outline", include_hidden: canManageCompetition.value ? 1 : 0, page_size: 100, order,
  }, signal);
}

function invalidateNoticeData() {
  requests.cancel("notice-options");
  noticeOptions.value = [];
  scheduleInitialized.value = false;
}

function openNoticeFromSchedule(row) {
  return router.push({
    name: "competitions",
    query: { tab: findSectionKeyByBuiltinView("notice", "notice"), notice: row.announcement },
  });
}

async function loadNoticeOptions() {
  if (!canSubmitCompetition.value) return;
  const controller = requests.replace("notice-options");
  try {
    const nextOptions = await readNoticeIndex(controller.signal, "oldest");
    if (!requests.isCurrent("notice-options", controller)) return;
    noticeOptions.value = nextOptions;
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("notice-options", controller)) return;
    noticeOptions.value = [];
  } finally {
    requests.release("notice-options", controller);
  }
}
async function ensureScheduleLoaded(force = false) {
  if (scheduleInitialized.value && !force) return;
  scheduleInitialized.value = true;
  await loadSchedules();
}

watch(
  () => [route.query.tab, route.query.practice, route.query.trick, route.query.notice, route.query.schedule, route.query.event],
  () => {
    if (route.name !== "competitions") return;
    activeTab.value = normalizeZoneTab(route.query.tab);
    if (zoneReady.value) syncZoneTabToRoute(activeTab.value);
  },
  { immediate: true },
);
watch(() => resolvedZoneSections.value, () => { const normalized = normalizeZoneTab(route.query.tab); activeTab.value = normalized; syncZoneTabToRoute(normalized); }, { deep: true });
watch(showScheduleEditor, (open) => { if (open && !noticeOptions.value.length) loadNoticeOptions(); });
watch(
  () => activeBuiltinView.value,
  async (value) => {
    if (value === "schedule") {
      await ensureScheduleLoaded();
      if (route.query.schedule) {
        await applyRouteScheduleQuery(route.query.schedule);
      }
      return;
    }
  }
);
watch(
  () => route.query.schedule,
  async (value) => {
    if (activeBuiltinView.value === "schedule") {
      await ensureScheduleLoaded();
      await applyRouteScheduleQuery(value);
    } else {
      focusedScheduleId.value = normalizePositiveId(value);
    }
  },
  { immediate: true }
);

onMounted(async () => {
  await loadCompetitionZoneNav();
  zoneReady.value = true;
  const normalized = normalizeZoneTab(route.query.tab);
  activeTab.value = normalized;
  syncZoneTabToRoute(normalized);
  try {
    if (activeBuiltinView.value === "schedule") {
      await ensureScheduleLoaded();
      await applyRouteScheduleQuery(route.query.schedule);
    }
  } catch (error) {
    ui.error(extractApiError(error, "赛事资料初始化失败"));
  }
});
</script>

<style scoped>
.competition-zone { width: min(1240px, 100%); margin: 0 auto; display: grid; grid-template-columns: minmax(0,1fr); gap: 16px; }
.zone-tabs { display: flex; gap: 7px; flex-wrap: wrap; align-items: center; }
.zone-tabs a { font-size: 14px; line-height: 22px; color: var(--text-soft); padding: 8px 13px; border-radius: 8px; }
.zone-tabs a:hover { background: var(--surface-strong); color: var(--accent); }
.zone-tabs a[aria-current] { background: var(--accent-soft); color: var(--accent); font-weight: 700; }
.zone-header { display: flex; align-items: baseline; flex-wrap: wrap; gap: 6px 18px; }
.zone-header h1 { font-size: clamp(25px, 2.45vw, 34px); line-height: 1.35; }
.zone-description, .zone-resource { color: var(--muted); font-size: 14px; margin: 0; }
.zone-resource a, a.zone-resource { color: var(--link); text-decoration: underline; }
@media (max-width: 650px) {
  .competition-zone { gap: 12px; }
  .zone-tabs { gap: 4px; }
  .zone-tabs a { font-size: 13px; padding: 6px 7px; }
  .zone-header { display: grid; gap: 4px; }
  .zone-description { font-size: 13px; }
}
.meta { color: var(--muted); }
.zone-block { display: grid; gap: 16px; }
.zone-contributors {
  border-top: 1px solid color-mix(in srgb, var(--hairline) 84%, transparent);
  padding-top: 18px;
}
.action-row, .table-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.editor-card { border-top: 1px solid color-mix(in srgb, var(--hairline) 84%, transparent); padding-top: 18px; }
.editor-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.editor-card-head h2 {
  margin: 0;
}
.editor-form {
  display: grid;
  gap: 12px;
}
.field-stack {
  display: grid;
  gap: 6px;
}
.field-label {
  font-size: 12px;
  font-weight: 700;
  color: var(--text-quiet);
}
.form-grid { display: grid; gap: 10px; }
.form-grid--schedule { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.form-span { grid-column: 1 / -1; }
.schedule-filter-card { display: grid; gap: 10px; }
.schedule-filter-row {
  display: grid;
  grid-template-columns: minmax(230px, 2fr) minmax(105px, .7fr) minmax(105px, .8fr) minmax(130px, 1.15fr) minmax(105px, .7fr);
  gap: 10px;
}
.schedule-filter-row :is(input, select) { width: 100%; min-width: 0; min-height: 44px; font-size: 14px; }
.schedule-filter-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 16px; }
.schedule-filter-actions strong { margin-right: auto; font-size: 15px; color: var(--text-strong); }
.schedule-text-btn, .schedule-references a {
  display: inline-flex; align-items: center; gap: 6px; min-height: 38px; padding: 0;
  background: transparent; border: none; font-size: 14px; font-weight: 600; color: var(--link); cursor: pointer;
}
.schedule-text-btn:disabled { cursor: wait; opacity: .68; }
.schedule-text-btn:hover:not(:disabled), .schedule-references a:hover { text-decoration: underline; text-underline-offset: 4px; }
.schedule-list { display: grid; list-style: none; margin: 0; padding: 0; border-radius: var(--radius-lg); border: 1px solid var(--panel-border); background: var(--surface); }
.schedule-list > li {
  min-width: 0; display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr) minmax(0, .8fr) auto;
  align-items: center; gap: 16px; padding: 20px 22px; scroll-margin-top: 92px; overflow-wrap: anywhere;
}
.schedule-list > li + li { border-top: 1px solid var(--hairline); }
.schedule-list > li:first-child { border-top-left-radius: var(--radius-lg); border-top-right-radius: var(--radius-lg); }
.schedule-list > li:last-child { border-bottom-left-radius: var(--radius-lg); border-bottom-right-radius: var(--radius-lg); }
.schedule-list .schedule-row--focused { background: var(--accent-soft); box-shadow: inset 4px 0 var(--accent); }
.schedule-info h2 { font-size: 18px; line-height: 1.5; color: var(--text-strong); margin: 0; }
.schedule-tags, .schedule-references { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; }
.schedule-tags { margin-top: 7px; font-size: 13px; color: var(--muted); }
.schedule-tags .is-upcoming { color: var(--accent); background: var(--accent-soft); padding: 3px 7px; border-radius: 5px; font-weight: 650; }
.schedule-details { display: grid; gap: 4px; font-size: 14px; }
.schedule-details > div { display: grid; grid-template-columns: 2.3em 1fr; gap: 6px; align-items: baseline; }
.schedule-details > div > span { color: var(--muted); }
.schedule-details strong { font-weight: 650; color: var(--text-strong); }
.schedule-references { font-size: 14px; }
@media (max-width: 1000px) {
  .schedule-filter-row { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
  .schedule-search-input { grid-column: 1 / -1; }
  .schedule-list > li { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
}
@media (max-width: 620px) {
  .schedule-filter-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .schedule-filter-row input { font-size: 16px; }
  .schedule-search-input::placeholder { font-size: 14px; }
  .schedule-filter-actions { gap: 5px 10px; }
  .schedule-filter-actions strong { font-size: 14px; }
  .schedule-list > li { grid-template-columns: minmax(0, 1fr); gap: 10px; padding: 16px; }
  .schedule-info h2 { font-size: 17px; }
  .schedule-references { justify-content: space-between; }
  .schedule-references .schedule-text-btn, .schedule-references a { min-height: 42px; }
}
@media (max-width: 720px) {
  .form-grid--schedule { grid-template-columns: 1fr; }
}
</style>
