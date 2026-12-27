<template>
  <section class="calendar-page">
    <section class="calendar-controls card">
      <div class="site-filter-toolbar">
        <div class="site-filter-grid" role="group" aria-label="比赛平台筛选">
          <UButton variant="ghost" color="neutral"
            type="button"
            class="site-chip site-chip--all"
            :class="{ 'site-chip--active': allSitesSelected }"
            :aria-pressed="allSitesSelected"
            @click="selectAllSites"
          >
            <span class="site-chip-name">全部平台</span>
            <span class="site-chip-count tabular-nums">{{ totalContestCount }}</span>
          </UButton>
          <UButton variant="ghost" color="neutral"
            v-for="item in sourceOptions"
            :key="item.key"
            type="button"
            class="site-chip"
            :class="{ 'site-chip--active': !allSitesSelected && isSiteSelected(item.key) }"
            :aria-pressed="!allSitesSelected && isSiteSelected(item.key)"
            @click="toggleSite(item.key)"
          >
            <span class="site-chip-name">{{ item.name }}</span>
            <span v-if="item.count" class="site-chip-count tabular-nums">{{ item.count }}</span>
          </UButton>
        </div>
        <div v-if="taxonomy.latest_sync_at" class="calendar-sync-meta meta tabular-nums">
          <span>最近同步：{{ formatDateTime(taxonomy.latest_sync_at) }}</span>
          <UButton variant="outline" color="neutral" size="sm" type="button" class="btn btn-mini" :disabled="loadingRows" @click="refreshAll">
            <RefreshCw :size="14" /> {{ loadingRows ? "刷新中..." : "刷新" }}
          </UButton>
        </div>
      </div>
    </section>

    <SkeletonBlock
      v-if="loadingRows && !rows.length"
      :lines="6"
      :line-height="20"
      label="正在加载近期赛事日历"
    />

    <EmptyErrorState
      v-else-if="loadError && !rows.length"
      tone="error"
      title="比赛日历加载失败"
      :description="loadError"
      action-label="重新加载"
      :busy="loadingRows"
      @action="refreshAll"
    />

    <template v-else>
      <section v-if="ongoingRows.length" class="calendar-section card">
        <header class="section-head">
          <h2 class="section-title">正在进行</h2>
          <span class="pill tabular-nums">{{ ongoingRows.length }}</span>
        </header>
        <div class="table-shell">
          <table class="contest-table">
            <thead>
              <tr>
                <th>平台</th>
                <th>赛事名称</th>
                <th>比赛时间</th>
                <th>时长</th>
                <th>参赛入口</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in ongoingRows" :key="rowKey(item)">
                <td data-label="平台">
                  <span class="site-badge">{{ siteLabel(item.source_site) }}</span>
                </td>
                <td data-label="赛事名称">
                  <div class="title-cell">
                    <strong>{{ item.title }}</strong>
                    <span v-if="item.organizer && item.organizer !== siteLabel(item.source_site)" class="meta">{{ item.organizer }}</span>
                  </div>
                </td>
                <td class="tabular-nums" data-label="比赛时间">{{ timeRange(item) }}</td>
                <td class="tabular-nums" data-label="时长">{{ duration(item) }}</td>
                <td data-label="参赛入口">
                  <a
                    v-if="resolveContestUrl(item)"
                    class="table-link"
                    :href="resolveContestUrl(item)"
                    target="_blank"
                    rel="noopener noreferrer"
                  >前往比赛 <ArrowUpRight :size="15" /></a>
                  <span v-else class="meta">-</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="calendar-section card" :class="{ 'is-loading': loadingRows }">
        <header class="section-head">
          <h2 class="section-title">即将开始</h2>
          <span class="pill tabular-nums">{{ upcomingRows.length }}</span>
        </header>
        <div class="table-shell">
          <table class="contest-table">
            <thead>
              <tr>
                <th>平台</th>
                <th>赛事名称</th>
                <th>比赛时间</th>
                <th>时长</th>
                <th>参赛入口</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in upcomingRows" :key="rowKey(item)">
                <td data-label="平台">
                  <span class="site-badge">{{ siteLabel(item.source_site) }}</span>
                </td>
                <td data-label="赛事名称">
                  <div class="title-cell">
                    <strong>{{ item.title }}</strong>
                    <span v-if="item.organizer && item.organizer !== siteLabel(item.source_site)" class="meta">{{ item.organizer }}</span>
                  </div>
                </td>
                <td class="tabular-nums" data-label="比赛时间">{{ timeRange(item) }}</td>
                <td class="tabular-nums" data-label="时长">{{ duration(item) }}</td>
                <td data-label="参赛入口">
                  <a
                    v-if="resolveContestUrl(item)"
                    class="table-link"
                    :href="resolveContestUrl(item)"
                    target="_blank"
                    rel="noopener noreferrer"
                  >前往比赛 <ArrowUpRight :size="15" /></a>
                  <span v-else class="meta">-</span>
                </td>
              </tr>
              <tr v-if="!upcomingRows.length" class="empty-row">
                <td colspan="5">当前所选平台暂无即将开始的比赛。</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="calendar-section card" :class="{ 'is-loading': loadingRows }">
        <header class="section-head">
          <h2 class="section-title">已经结束</h2>
          <span class="pill tabular-nums">{{ finishedRows.length }}</span>
        </header>
        <div class="table-shell">
          <table class="contest-table">
            <thead>
              <tr>
                <th>平台</th>
                <th>赛事名称</th>
                <th>比赛时间</th>
                <th>时长</th>
                <th>参赛入口</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in finishedRows" :key="rowKey(item)">
                <td data-label="平台">
                  <span class="site-badge">{{ siteLabel(item.source_site) }}</span>
                </td>
                <td data-label="赛事名称">
                  <div class="title-cell">
                    <strong>{{ item.title }}</strong>
                    <span v-if="item.organizer && item.organizer !== siteLabel(item.source_site)" class="meta">{{ item.organizer }}</span>
                  </div>
                </td>
                <td class="tabular-nums" data-label="比赛时间">{{ timeRange(item) }}</td>
                <td class="tabular-nums" data-label="时长">{{ duration(item) }}</td>
                <td data-label="参赛入口">
                  <a
                    v-if="resolveContestUrl(item)"
                    class="table-link"
                    :href="resolveContestUrl(item)"
                    target="_blank"
                    rel="noopener noreferrer"
                  >前往比赛 <ArrowUpRight :size="15" /></a>
                  <span v-else class="meta">-</span>
                </td>
              </tr>
              <tr v-if="!finishedRows.length" class="empty-row">
                <td colspan="5">当前所选平台暂无已结束的近期比赛。</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </section>
</template>

<script setup>
import { ArrowUpRight, RefreshCw } from "@lucide/vue";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import EmptyErrorState from "../components/EmptyErrorState.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { useRequestControllers } from "../composables/useRequestControllers";
import api, { isRequestCanceled } from "../services/api";
import { useUiStore } from "../stores/ui";
import { extractApiError, formatDateTime, formatDurationZh } from "../utils/format";
import { sanitizeHref } from "../utils/url";

const ui = useUiStore();

const defaultSources = [
  { key: "codeforces", name: "Codeforces", count: 0 },
  { key: "atcoder", name: "AtCoder", count: 0 },
  { key: "nowcoder", name: "牛客", count: 0 },
  { key: "luogu", name: "洛谷", count: 0 },
];

const taxonomy = ref({
  sources: defaultSources,
  count: 0,
  latest_sync_at: "",
});
const rows = ref([]);
const loadingRows = ref(false);
const loadingTaxonomy = ref(false);
const loadError = ref("");
const selectedSites = ref(defaultSources.map((item) => item.key));
const nowTick = ref(Date.now());
let ticker = null;
const requests = useRequestControllers();

function extractRows(payload) {
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.results)) return payload.results;
  return [];
}

function nextPageFromUrl(value) {
  if (!value) return null;
  try {
    const parsed = new URL(value, window.location.origin);
    const page = Number(parsed.searchParams.get("page"));
    return Number.isFinite(page) && page > 0 ? page : null;
  } catch {
    return null;
  }
}

async function fetchAll(path, params = {}, signal) {
  const merged = [];
  let page = 1;
  while (page) {
    const { data } = await api.get(path, { params: { ...params, page }, signal });
    if (Array.isArray(data)) {
      merged.push(...data);
      break;
    }
    merged.push(...extractRows(data));
    page = nextPageFromUrl(data?.next);
  }
  return merged;
}

function getErrorText(error, fallback = "加载失败") {
  const payload = error?.response?.data;
  if (!payload) return fallback;
  if (typeof payload === "string") return payload;
  if (typeof payload?.detail === "string") return payload.detail;
  return fallback;
}

const sourceOptions = computed(() => {
  const map = new Map(defaultSources.map((item) => [item.key, { ...item }]));
  for (const item of Array.isArray(taxonomy.value?.sources) ? taxonomy.value.sources : []) {
    if (!map.has(item.key)) continue;
    map.set(item.key, {
      ...map.get(item.key),
      count: Number(item.count || 0),
      name: item.name || map.get(item.key).name,
    });
  }
  return [...map.values()];
});

const filteredRows = computed(() => {
  const selected = new Set(selectedSites.value);
  return rows.value.filter((item) => selected.has(item.source_site));
});

function toTimeMs(value) {
  const parsed = new Date(value || "");
  return Number.isNaN(parsed.getTime()) ? 0 : parsed.getTime();
}

const ongoingRows = computed(() => {
  const now = nowTick.value;
  return filteredRows.value
    .filter((item) => {
      const start = toTimeMs(item.start_time);
      const end = toTimeMs(item.end_time);
      return start && end && start <= now && now < end;
    })
    .sort((a, b) => toTimeMs(a.end_time) - toTimeMs(b.end_time));
});

const upcomingRows = computed(() => {
  const now = nowTick.value;
  return filteredRows.value
    .filter((item) => {
      const start = toTimeMs(item.start_time);
      return start > now;
    })
    .sort((a, b) => toTimeMs(a.start_time) - toTimeMs(b.start_time));
});

const finishedRows = computed(() => {
  const now = nowTick.value;
  return filteredRows.value
    .filter((item) => {
      const end = toTimeMs(item.end_time);
      return end && end <= now;
    })
    .sort((a, b) => toTimeMs(b.end_time) - toTimeMs(a.end_time));
});

function rowKey(item) {
  return `${item.source_site}-${item.source_id}`;
}

function siteLabel(siteKey) {
  return sourceOptions.value.find((item) => item.key === siteKey)?.name || siteKey || "-";
}

const allSitesSelected = ref(true);

const totalContestCount = computed(() =>
  Number(taxonomy.value?.count || rows.value.length || 0),
);

function duration(item) {
  const totalSeconds = Number(item?.duration_seconds || 0);
  if (totalSeconds > 0) {
    const days = Math.floor(totalSeconds / 86400);
    const hours = Math.floor((totalSeconds % 86400) / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);
    const parts = [];
    if (days) parts.push(`${days} 天`);
    if (hours) parts.push(`${hours} 小时`);
    if (minutes || !parts.length) parts.push(`${minutes} 分钟`);
    return parts.join(" ");
  }
  const byRange = formatDurationZh(item?.start_time, item?.end_time);
  if (byRange && byRange !== "-") return byRange;
  return item?.duration_label || "-";
}

function timeRange(item) {
  const range = item?.time_range_label || `${formatDateTime(item?.start_time)} - ${formatDateTime(item?.end_time)}`;
  return range.replace(/^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) - \1 /, "$1 $2 – ");
}

function resolveContestUrl(item) {
  const fallbackUrl = sanitizeHref(item?.url, { allowRelative: false });
  if (item?.source_site !== "codeforces") {
    return fallbackUrl;
  }

  const contestId = String(item?.source_id || "").trim();
  if (!contestId) {
    return fallbackUrl;
  }

  const path = toTimeMs(item?.start_time) > nowTick.value ? "contests" : "contest";
  return sanitizeHref(`https://codeforces.com/${path}/${encodeURIComponent(contestId)}`, {
    allowRelative: false,
  });
}

function isSiteSelected(key) {
  return selectedSites.value.includes(key);
}

function toggleSite(key) {
  if (!key) return;
  if (allSitesSelected.value) {
    allSitesSelected.value = false;
    selectedSites.value = [key];
    return;
  }
  if (selectedSites.value.includes(key)) {
    const next = selectedSites.value.filter((item) => item !== key);
    selectedSites.value = next;
    return;
  }
  const next = [...selectedSites.value, key];
  selectedSites.value = next;
}

function selectAllSites() {
  selectedSites.value = sourceOptions.value.map((item) => item.key);
  allSitesSelected.value = true;
}

async function loadTaxonomy() {
  const controller = requests.replace("taxonomy");
  loadingTaxonomy.value = true;
  try {
    const { data } = await api.get("/competition-calendar/taxonomy/", {
      signal: controller.signal,
    });
    if (!requests.isCurrent("taxonomy", controller)) return;
    taxonomy.value = {
      sources: Array.isArray(data?.sources) ? data.sources : defaultSources,
      count: Number(data?.count || 0),
      latest_sync_at: data?.latest_sync_at || "",
    };
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("taxonomy", controller)) return;
    taxonomy.value = {
      sources: defaultSources,
      count: 0,
      latest_sync_at: "",
    };
    ui.error(extractApiError(error, "读取比赛日历来源失败"));
  } finally {
    if (requests.release("taxonomy", controller)) {
      loadingTaxonomy.value = false;
    }
  }
}

async function loadRows() {
  const controller = requests.replace("rows");
  loadingRows.value = true;
  loadError.value = "";
  try {
    const nextRows = await fetchAll("/competition-calendar/", { order: "asc" }, controller.signal);
    if (!requests.isCurrent("rows", controller)) return;
    rows.value = nextRows;
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("rows", controller)) return;
    const msg = extractApiError(error, "读取比赛日历失败");
    loadError.value = msg;
    if (!rows.value.length) {
      ui.error(msg);
    }
  } finally {
    if (requests.release("rows", controller)) {
      loadingRows.value = false;
    }
  }
}

async function refreshAll() {
  await Promise.all([loadTaxonomy(), loadRows()]);
}

function startClock() {
  stopClock();
  ticker = window.setInterval(() => {
    nowTick.value = Date.now();
  }, 60000);
}

function stopClock() {
  if (ticker) {
    window.clearInterval(ticker);
    ticker = null;
  }
}

onMounted(async () => {
  startClock();
  await refreshAll();
});

onBeforeUnmount(() => {
  stopClock();
});
</script>

<style scoped>
.calendar-page {display:grid;gap:24px;min-width:0}
.calendar-page .card {padding:0;background:transparent;border:0;box-shadow:none}
.site-filter-toolbar,.site-filter-grid,.calendar-sync-meta,.section-head {display:flex;align-items:center;flex-wrap:wrap;gap:8px}
.site-filter-toolbar {justify-content:space-between;gap:14px}
.site-filter-grid .site-chip {gap:6px;padding:7px 10px;border-radius:8px;color:var(--ui-text-toned);font-size:14px}
.site-chip-count {font-size:12px;opacity:.8}
.site-filter-grid .site-chip--active {background:var(--ui-color-primary-50);color:var(--ui-primary-text);font-weight:600}
.calendar-sync-meta {font-size:12px}
.calendar-section .section-head {justify-content:flex-start;margin:0 0 12px}
.section-head .section-title {margin:0;font-size:17px;font-weight:650;line-height:24px}
.section-head .pill,.site-badge {display:inline-flex;background:var(--ui-bg-muted);border-radius:6px;padding:3px 8px;color:var(--ui-text-toned);font-size:12px;white-space:nowrap}
.section-head .pill {justify-content:center;min-width:22px;padding:0 7px;line-height:22px;color:var(--ui-primary-text);background:var(--ui-color-primary-50)}
.table-shell {border:1px solid var(--ui-border);border-radius:12px;overflow:hidden;background:var(--ui-bg)}
.contest-table {width:100%;border-collapse:collapse;font-size:14px}
.contest-table :is(td,th) {text-align:left;padding:13px 16px}
.contest-table th {background:var(--ui-bg-muted);font-size:13px;color:var(--ui-text-muted);font-weight:500}
.contest-table td {border-top:1px solid var(--ui-border)}
@media(min-width:921px){
  .contest-table th:first-child {width:13%}
  .contest-table th:nth-child(3) {width:25%}
  .contest-table th:nth-child(4) {width:10%}
}
.contest-table td:nth-child(2) {width:42%;overflow-wrap:anywhere}
.contest-table td:nth-child(3),.contest-table td:nth-child(4) {font-size:13px;color:var(--ui-text-toned)}
.title-cell strong {font-weight:600}
.title-cell span {display:block;font-size:12px;margin-top:4px}
.table-link {display:inline-flex;align-items:center;gap:3px;white-space:nowrap;color:var(--ui-primary-text);font-weight:500}
.table-link:hover {text-decoration:underline}
.contest-table tr:hover {background:var(--ui-bg-muted)}
.empty-row td {text-align:center;color:var(--ui-text-muted);padding:22px}
@media(max-width:920px){
  .contest-table,.contest-table tbody,.empty-row,.empty-row td {display:block}
  .contest-table thead {display:none}
  .contest-table tr:not(.empty-row) {display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:7px 5px;padding:14px}
  .contest-table tr+tr {border-top:1px solid var(--ui-border)}
  .contest-table td {padding:0;border:0}
  .contest-table td:nth-child(2) {grid-column:1/-1;width:auto}
  .contest-table td:nth-child(5) {grid-area:1/2;justify-self:end;font-size:13px}
  .contest-table td:nth-child(4) {justify-self:end}
  .site-filter-grid {gap:3px}
}
</style>
