<template>
  <section class="calendar-page">
    <div class="calendar-controls">
      <div class="site-filter-grid" role="group" aria-label="比赛平台筛选，可多选">
        <button type="button" class="site-chip" :aria-pressed="allSitesSelected" @click="selectAllSites">
          全部平台 <span>{{ totalContestCount }}</span>
        </button>
        <button v-for="item in sourceOptions" :key="item.key" type="button" class="site-chip"
          :aria-pressed="!allSitesSelected && isSiteSelected(item.key)" @click="toggleSite(item.key)">
          {{ item.name }} <span>{{ item.count }}</span>
        </button>
      </div>
      <div class="calendar-sync-meta">
        <span v-if="taxonomy.latest_sync_at">最近同步 {{ calendarInstant(taxonomy.latest_sync_at) }}</span>
        <span v-else>可同时选择多个平台</span>
        <button class="refresh" type="button" :disabled="loadingRows" @click="refreshAll">
          {{ loadingRows ? "刷新中…" : "刷新" }}
        </button>
      </div>
    </div>
    <SkeletonBlock v-if="loadingRows && !ready" :lines="6" :line-height="20" label="正在加载线上赛历" />
    <EmptyErrorState v-else-if="loadError && !ready" tone="error" title="赛历加载失败"
      :description="loadError" action-label="重新加载" :busy="loadingRows" @action="refreshAll" />

    <template v-else>
      <p v-if="loadError" role="status" class="notice">
        {{ historyFailed ? "往期比赛加载失败，当前赛程已保留。" : "刷新未完成，以下仍是上次加载的赛程。" }}
        <button class="refresh" type="button" @click="historyFailed ? togglePast() : refreshAll()">重试</button>
      </p>
      <p v-if="requestedId && !requestedEvent && !loadingRows && !loadError" class="notice" role="status">
        当前赛历里找不到这场比赛，可能已超出收录日期。
        <button type="button" class="refresh" @click="clearEvent">查看全部</button>
      </p>
      <section v-for="group in groups" :key="group.id" class="calendar-section"
        :aria-labelledby="'calendar-' + group.id" :aria-busy="loadingRows">
        <header class="section-head">
          <h2 :id="'calendar-' + group.id">
            <i v-if="group.id === 'live'" aria-hidden="true"></i>
            {{ group.title }}<span class="count">{{ group.count }}</span>
          </h2>
          <button v-if="group.id === 'past' && group.count" class="refresh" type="button"
            :aria-expanded="showPast" aria-controls="past-events" :disabled="loadingRows" @click="togglePast">
            {{ showPast ? "收起已结束的比赛" : loadingRows ? "正在读取…" : "展开已结束的比赛" }}
          </button>
        </header>
        <p v-if="!group.count" class="no-events">
          {{ group.id === "past" ? "暂无已结束的比赛。" : "所选平台暂无即将开始的比赛。" }}
          <button v-if="!allSitesSelected" type="button" class="refresh" @click="selectAllSites">查看全部平台</button>
        </p>
        <ol v-else v-show="group.id !== 'past' || showPast" :id="group.id + '-events'" class="event-list">
          <li v-for="event in group.rows" :key="rowKey(event)" :id="'calendar-event-' + event.id"
            class="contest-row" :class="{ focused: event.id === requestedId }" tabindex="-1">
            <div class="when">
              <time :datetime="event.start_time">{{ event.period.day }}</time>
              <span>{{ event.period.hours }}</span>
            </div>
            <div class="event-info">
              <h3>{{ event.title }}</h3>
              <div class="event-meta">
                <span class="site-badge">{{ siteLabel(event.source_site) }}</span>
                <span>{{ duration(event) }}</span>
                <span v-if="event.organizer && event.organizer !== siteLabel(event.source_site)">{{ event.organizer }}</span>
              </div>
            </div>
            <div class="contest-actions">
              <a v-if="event.link" :href="event.link" class="table-link" target="_blank" rel="noopener noreferrer"
                :aria-label="'赛事官网，' + event.title + '（在新标签页打开）'">赛事官网 <span aria-hidden="true">↗</span></a>
              <span v-else class="unavailable">暂无官网</span>
              <CopyPublicLink :path="contestPath('calendar', event)" :label="'复制链接，' + event.title" />
              <CalendarDownload v-if="group.id !== 'past'" :event="event" />
            </div>
          </li>
        </ol>
      </section>
    </template>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import EmptyErrorState from "../components/EmptyErrorState.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { useRequestControllers } from "../composables/useRequestControllers";
import { useContestClock } from "../composables/useContestClock";
import { hasActiveOverlay } from "../composables/useOverlayA11y";
import { readCalendarPages, finishedCount } from "../services/calendarReader";
import api, { isRequestCanceled } from "../services/api";
import { extractApiError, formatDurationZh } from "../utils/format";
import { calendarInstant, calendarPeriod, contestUrl } from "../utils/contestCalendar";
import { safeScrollIntoView } from "../utils/motion";
import CalendarDownload from "../components/training/CalendarDownload.vue";
import CopyPublicLink from "../components/CopyPublicLink.vue";
import { contestPath } from "../utils/publicLinks";

const route = useRoute();
const router = useRouter();
const showPast = ref(false);
const requestedId = computed(() => {
  const value = route.query.event;
  return typeof value === "string" && /^[1-9]\d*$/.test(value) && Number.isSafeInteger(Number(value)) ? Number(value) : null;
});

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
const requestedEvent = computed(() => requestedId.value ? rows.value.find(item => item.id === requestedId.value) : null);
watch([requestedEvent, () => route.fullPath], ([event]) => {
  if (route.name === "competitions") document.title = (event?.title || "线上赛历") + " · AlgoWiki";
}, { immediate: true, flush: "post" });
const loadingRows = ref(true);
const ready = ref(false);
const complete = ref(false);
const historyFailed = ref(false);
const loadError = ref("");
const selectedSites = ref(defaultSources.map((item) => item.key));
const nowTick = useContestClock(rows);
const requests = useRequestControllers();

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
  if (complete.value) {
    for (const site of map.values()) site.count = 0;
    for (const event of rows.value) {
      const site = map.get(event.source_site);
      if (site) site.count++;
    }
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

const allSitesSelected = computed(() => {
  const keys = sourceOptions.value.map((item) => item.key);
  return keys.length > 0 && keys.every((key) => selectedSites.value.includes(key));
});

const totalContestCount = computed(() =>
  complete.value ? rows.value.length : Number(taxonomy.value?.count || 0),
);

function duration(item) {
  const totalSeconds = Number(item?.duration_seconds || 0);
  if (totalSeconds > 0) {
    if (totalSeconds < 60) return "不足 1 分钟";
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

const groups = computed(() => [
  { id: "live", title: "正在进行", rows: ongoingRows.value },
  { id: "future", title: "即将开始", rows: upcomingRows.value },
  { id: "past", title: "已经结束", rows: finishedRows.value },
].filter(group => group.id !== "live" || group.rows.length).map(group => ({
  ...group,
  count: group.id === "past" ? finishedCount(
    sourceOptions.value, selectedSites.value, ongoingRows.value.length + upcomingRows.value.length, group.rows.length,
  ) : group.rows.length,
  rows: group.id === "past" && !showPast.value ? [] : group.rows.map(item => ({
    ...item, period: calendarPeriod(item, nowTick.value), link: contestUrl(item, nowTick.value),
  })),
})));

function clearEvent() {
  if (!requestedId.value) return;
  const query = { ...route.query };
  delete query.event;
  router.replace({ query });
}

watch(requestedEvent, async (event, previous) => {
  if (!event || event.id === previous?.id) return;
  if (!isSiteSelected(event.source_site)) selectedSites.value = sourceOptions.value.map(site => site.key);
  if (toTimeMs(event.end_time) <= nowTick.value) showPast.value = true;
  await nextTick();
  if (requestedId.value !== event.id) return;
  const target = document.getElementById("calendar-event-" + event.id);
  target?.focus({ preventScroll: true });
  safeScrollIntoView(target, { block: "center" });
}, { flush: "post" });

function isSiteSelected(key) {
  return selectedSites.value.includes(key);
}

function toggleSite(key) {
  if (!key) return;
  clearEvent();
  const allKeys = sourceOptions.value.map((item) => item.key);
  if (allSitesSelected.value) {
    selectedSites.value = [key];
    return;
  }
  if (selectedSites.value.includes(key)) {
    const next = selectedSites.value.filter((item) => item !== key);
    selectedSites.value = next.length ? next : allKeys;
    return;
  }
  const next = [...selectedSites.value, key];
  selectedSites.value = next.length >= allKeys.length ? allKeys : next;
}

function selectAllSites() {
  clearEvent();
  selectedSites.value = sourceOptions.value.map((item) => item.key);
}

async function loadRows(includeHistory, expanding = false) {
  const controller = requests.replace("rows");
  loadingRows.value = true;
  loadError.value = "";
  historyFailed.value = false;
  try {
    const result = await readCalendarPages(async (params) => {
      const { data } = await api.get("/competition-calendar/", { params, signal: controller.signal });
      return data;
    }, includeHistory);
    if (!requests.isCurrent("rows", controller)) return;
    taxonomy.value = result.calendar;
    complete.value = result.complete;
    rows.value = result.rows;
    ready.value = true;
    if (expanding) showPast.value = true;
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("rows", controller)) return;
    historyFailed.value = expanding;
    loadError.value = extractApiError(error, "读取比赛日历失败");
  } finally {
    if (requests.release("rows", controller)) loadingRows.value = false;
  }
}

function refreshAll() {
  return loadRows(showPast.value || Boolean(requestedId.value));
}

function togglePast() {
  if (loadingRows.value) return;
  if (!showPast.value && !complete.value) return loadRows(true, true);
  showPast.value = !showPast.value;
}

watch(requestedId, (id) => {
  // The route can change when a source is opened inside the calendar.
  // Request the complete collection for a deep link, including past events.
  if (id && !complete.value) void loadRows(true);
});

watch(nowTick, async (now, before) => {
  const event = requestedEvent.value;
  if (!event || document.hidden) return;
  const start = toTimeMs(event.start_time);
  const end = toTimeMs(event.end_time);
  const ended = before < end && now >= end;
  if (!ended && !(before < start && now >= start)) return;
  if (ended) showPast.value = true;

  // The keyed row is replaced when it moves between lists. Keep its position
  // only if the reader is still looking at this particular contest.
  const id = "calendar-event-" + event.id;
  const previous = document.getElementById(id);
  const rect = previous?.getBoundingClientRect();
  if (!rect || rect.bottom < 96 || rect.top >= window.innerHeight || hasActiveOverlay()) return;
  const focused = previous.contains(document.activeElement);
  await nextTick();
  if (requestedId.value !== event.id || document.hidden || hasActiveOverlay()) return;
  const target = document.getElementById(id);
  if (!target) return;
  if (focused && document.activeElement === document.body) target.focus({ preventScroll: true });
  window.scrollBy({ top: target.getBoundingClientRect().top - rect.top, behavior: "instant" });
});

onMounted(refreshAll);
</script>

<style scoped>
.calendar-page { width: min(1360px, 100%); margin-inline: auto; display: grid; gap: 22px; }
.calendar-controls { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px 14px; }
.site-filter-grid, .calendar-sync-meta, .event-meta, .contest-actions, .section-head, h2, .site-chip {
  display: flex; align-items: center;
}
.site-filter-grid { gap: 8px; flex-wrap: wrap; }
.site-chip { min-height: 42px; justify-content: center; gap: 8px; padding: 8px 15px;
  font: inherit; font-size: 14px; font-weight: 600; color: var(--text-strong); border-radius: var(--radius-md);
  background: var(--surface); border: 1px solid var(--hairline-strong); cursor: pointer; }
.site-chip span, .count { font-size: 13px; font-weight: 500; font-variant-numeric: tabular-nums; }
.site-chip:hover, .site-chip[aria-pressed=true] { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }
.site-chip[aria-pressed=true] { box-shadow: inset 0 0 0 1px var(--accent); }
.calendar-sync-meta, .no-events, .notice, .unavailable { color: var(--muted); font-size: 14px; }
.calendar-sync-meta { flex-wrap: wrap; gap: 6px 18px; }
.refresh, .table-link { color: var(--link); font: inherit; font-weight: 600; font-size: 14px; cursor: pointer; }
.refresh { padding: 5px 0; background: transparent; border: 0; min-height: 36px; }
.refresh:disabled { cursor: wait; opacity: .7; }
.refresh:hover:not(:disabled), .table-link:hover { text-decoration: underline; text-underline-offset: 3px; }
.section-head { gap: 10px; justify-content: space-between; margin-bottom: 10px; }
h2, h3, p { margin: 0; }
h2 { gap: 9px; color: var(--text-strong); font-size: 21px; font-weight: 700; }
h2 i { width: 9px; height: 9px; border-radius: 50%; background: var(--accent); }
.count { border-radius: 6px; padding: 3px 7px; color: var(--muted); background: var(--surface-soft); }
.no-events { padding: 16px 0; border-top: 1px solid var(--hairline); }
.notice { padding: 10px 16px; background: var(--surface-soft); border-radius: var(--radius-md); }
.event-list { padding: 0; margin: 0; list-style: none; border: 1px solid var(--panel-border); border-radius: var(--radius-lg); background: var(--surface); }
.contest-row { display: grid; grid-template-columns: minmax(156px, 17%) minmax(0, 1fr) auto;
  padding: 18px 22px; gap: 20px; align-items: center; scroll-margin-top: 96px; }
.contest-row + .contest-row { border-top: 1px solid var(--hairline); }
.contest-row:first-child { border-radius: var(--radius-lg) var(--radius-lg) 0 0; }
.contest-row:last-child { border-bottom-left-radius: var(--radius-lg); border-bottom-right-radius: var(--radius-lg); }
.contest-row.focused { background: var(--accent-soft); box-shadow: inset 4px 0 var(--accent); }
.when { display: grid; gap: 6px; font-size: 14px; font-variant-numeric: tabular-nums; color: var(--text-soft); }
.when time { color: var(--text-strong); font-weight: 650; font-size: 16px; }
.event-info { display: grid; gap: 7px; overflow-wrap: anywhere; }
h3 { font-size: 17px; color: var(--text-strong); font-weight: 650; line-height: 1.45; }
.event-meta { flex-wrap: wrap; color: var(--muted); font-size: 13px; gap: 5px 12px; }
.site-badge { padding: 3px 8px; border-radius: 5px; color: var(--accent); font-weight: 650; background: var(--accent-soft); }
.contest-actions { gap: 8px 14px; flex-wrap: wrap; }
.table-link { display: inline-flex; gap: 5px; min-height: 40px; align-items: center; }
@media (max-width: 840px) {
  .calendar-page { gap: 16px; }
  .calendar-controls { display: grid; gap: 6px; }
  .site-filter-grid { gap: 6px; }
  .site-chip { min-height: 38px; gap: 6px; padding: 6px 11px; font-size: 13px; }
  .site-chip span { font-size: 12px; }
  .calendar-sync-meta { justify-content: space-between; font-size: 13px; }
  h2 { font-size: 18px; }
  .contest-row { grid-template-columns: 1fr; gap: 10px; padding: 14px 16px; }
  .when { display: flex; gap: 4px 12px; align-items: baseline; flex-wrap: wrap; }
  .when time { color: var(--accent); font-size: 15px; }
  h3 { font-size: 16px; }
  .contest-actions { justify-content: space-between; gap: 4px 8px; }
  .contest-actions :deep(.calendar-save), .table-link { min-height: 42px; }
}
@media (max-width: 375px) {
  .contest-actions :deep(.copy-public-link svg) { display: none; }
  .contest-actions .table-link { font-size: 14px; }
  .site-chip { padding-inline: 8px; }
  .contest-row { padding-inline: 12px; }
}
</style>
