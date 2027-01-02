<template>
  <div class="knowledge-desk">
    <div class="knowledge-main">
      <section class="start" aria-labelledby="wiki-title">
        <WikiBooks class="wiki-art" />
        <div class="start-content">
          <p class="eyebrow">ICPC <i></i> CCPC</p>
          <h1 id="wiki-title">算法竞赛知识库</h1>
          <p class="intro">查赛制、读术语、看校队经验。</p>
          <form role="search" aria-label="首页搜索" @submit.prevent="search">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>
            </svg>
            <input id="wiki-query" v-model="keyword" maxlength="120" type="search" aria-label="搜索全站内容" autocomplete="off" placeholder="搜术语、赛事、工具或文章" />
            <button type="submit">搜索</button>
          </form>
          <nav class="reading-links" aria-label="入门导读">
            <RouterLink :to="beginner">新生入门</RouterLink>
            <RouterLink v-for="link in quickLinks" :key="link.label" :to="link.to">{{ link.label }}</RouterLink>
            <RouterLink to="/wiki">浏览 Wiki →</RouterLink>
          </nav>
        </div>
      </section>

      <section class="upcoming" aria-labelledby="upcoming-title">
        <header>
          <h2 id="upcoming-title">近期线上赛</h2>
          <RouterLink v-if="calendar" :to="calendar">全部赛历</RouterLink>
        </header>
        <div v-if="loading" class="schedule-state" role="status">正在获取比赛时间…</div>
        <div v-else-if="failure && !events.length" class="schedule-state">
          <p>暂时无法获取赛程</p>
          <button type="button" class="btn" @click="loadOverview">重新加载</button>
        </div>
        <ul v-else-if="events.length" class="agenda" :class="{ 'agenda-live': events.some(item => item.status === 'ongoing') }">
          <li v-for="event in events" :key="event.id">
            <time :datetime="event.status === 'ongoing' ? event.end_time : event.start_time">
              <strong :class="{ live: event.status === 'ongoing' }">{{ event.status === "ongoing" ? "进行中" : contestTime(event.start_time, today).day }}</strong>
              <span>{{ event.status === "ongoing" ? contestTime(event.end_time, today).clock + " 结束" : contestTime(event.start_time, today).clock }}</span>
            </time>
            <div class="event-title">
              <a
                v-if="contestUrl(event)" :href="contestUrl(event)" target="_blank" rel="noopener noreferrer"
                :title="event.title + '（在新标签页打开比赛）'"
              >{{ event.title }}</a>
              <strong v-else>{{ event.title }}</strong>
              <span>{{ event.source_site_label }} · {{ event.duration_label || "时长待定" }}</span>
            </div>
            <CalendarDownload :event="event" compact />
          </li>
        </ul>
        <div v-else class="schedule-state">
          <p>近期还没有已公布的线上赛。</p>
          <RouterLink v-if="archive" :to="archive">查阅往届赛事资料</RouterLink>
        </div>
        <p v-if="failure && events.length" class="timezone" role="status">
          更新未完成，仍显示上次读取的赛程。
          <button type="button" @click="loadOverview">重试</button>
        </p>
        <p v-else-if="events.length" class="timezone">北京时间，点日历图标可保存赛程</p>
      </section>
    </div>

    <section id="support-project" class="support" aria-labelledby="support-title">
      <svg class="support-stars" width="212" height="92" viewBox="0 0 212 92" fill="none" aria-hidden="true">
        <path d="m8 79 47-38 39 12 44-39 62 44" stroke="#6c8b9b" stroke-dasharray="3 5"/>
        <circle cx="55" cy="41" r="3" fill="#72b3ae"/><circle cx="138" cy="14" r="3" fill="#80bfc0"/>
        <path d="m94 38 3 11 11 4-11 3-3 11-3-11-11-3 11-4zM164 52l2 7 7 2-7 2-2 7-2-7-7-2 7-2z" fill="#ffd773"/>
      </svg>
      <div class="support-icon" aria-hidden="true">
        <svg width="29" height="29" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round">
          <circle cx="6" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="6" r="2.5"/>
          <path d="M6 8v8m12-7c0 6-10 2-12 7"/>
        </svg>
      </div>
      <div class="support-copy">
        <h2 id="support-title">在 GitHub 支持 AlgoWiki</h2>
        <p>这份 Wiki 由社区共同维护。如果它帮到了你，欢迎给项目点一颗星。</p>
      </div>
      <a class="star-link" href="https://github.com/NullResot/AlgoWiki" target="_blank" rel="noopener noreferrer" aria-label="去 GitHub 点 Star（在新标签页打开 AlgoWiki 官方仓库）">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <path d="m12 1.7 3.18 6.56 7.25 1.04-5.25 5.08 1.25 7.17L12 18.13l-6.43 3.42 1.25-7.17L1.57 9.3l7.25-1.04z"/>
        </svg>
        去 GitHub 点 Star
        <span aria-hidden="true">↗</span>
      </a>
    </section>

    <section v-if="resume || auth.isAuthenticated || guestCount" class="resume" aria-label="继续阅读和收藏">
      <div v-if="resume" class="resume-line">
        <span>上次阅读</span>
        <RouterLink :to="readingRoute(resume)">{{ resume.title }}</RouterLink>
        <button type="button" class="forget" aria-label="清除上次阅读记录" title="清除本机阅读记录" @click="forget">×</button>
      </div>
      <RouterLink v-if="auth.isAuthenticated || guestCount" class="saved-link"
        :to="auth.isAuthenticated ? '/profile/stars' : '/bookmarks'">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true" stroke="currentColor"
          stroke-width="1.8" stroke-linejoin="round">
          <path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1Z"/>
        </svg>
        {{ auth.isAuthenticated ? "我的收藏" : "本机收藏（" + guestCount + "）" }}
        <span aria-hidden="true">→</span>
      </RouterLink>
    </section>
    <nav class="task-list" aria-label="常用资料和社区">
      <RouterLink v-for="item in shortcuts" :key="item.name" :to="item.to" class="shortcut">
        <span class="shortcut-icon">
          <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path :d="item.icon" />
          </svg>
        </span>
        <span><strong>{{ item.name }}</strong><small>{{ item.description }}</small></span>
      </RouterLink>
    </nav>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";
import { useContestClock } from "../composables/useContestClock";
import { useLocalArticles } from "../composables/useLocalArticles";
import { useSectionNav } from "../composables/useSectionNav";
import { getShanghaiDateKey } from "../features/pulse/pulseState";
import { contestTime, contestUrl } from "../utils/contestCalendar";
import {
  guestProgressKey, lastReading, readingKey, readingRoute, readGuestProgress, stageRoute, wikiSectionRoute, zoneRoute,
} from "../utils/training";
import api from "../services/api";
import WikiBooks from "./WikiBooks.vue";
import CalendarDownload from "./training/CalendarDownload.vue";

type Guide = { id: number; title: string; category: string };
type Contest = {
  id: number; title: string; source_site_label: string; duration_label: string;
  start_time: string; end_time: string; status: string;
};
const auth = useAuthStore();
const router = useRouter();
const { competitionZoneNav } = useCompetitionZoneNav();
const { sectionNav } = useSectionNav();
const calendar = computed(() => zoneRoute(competitionZoneNav.value, "calendar"));
const archive = computed(() => zoneRoute(competitionZoneNav.value, "practice"));
const resume = shallowRef<Guide | null>(null);
const { entries: savedArticles } = useLocalArticles();
const savedContests = ref(0);
const guestCount = computed(() => savedArticles.value.length + savedContests.value);
const guides = shallowRef<Guide[]>([]);
const schedule = shallowRef<Contest[]>([]);
const tick = useContestClock(schedule);
const today = computed(() => getShanghaiDateKey(new Date(tick.value)));
const events = computed(() => schedule.value
  .filter(item => Date.parse(item.end_time) > tick.value)
  .map(item => ({ ...item, status: Date.parse(item.start_time) <= tick.value ? "ongoing" : "upcoming" })));
const loading = ref(true);
const failure = ref(false);
const keyword = ref("");
let controller: AbortController | undefined;

function search() {
  const q = keyword.value.trim();
  router.push({ name: "search", query: q ? { q } : {} });
}

const beginner = computed(() => stageRoute(guides.value, "start"));
const quickLinks = computed(() => [
  { label: "常见术语", topic: "常见术语" },
  { label: "竞赛规则", topic: "竞赛概念" },
].flatMap(({ label, topic }) => {
  const to = wikiSectionRoute(sectionNav.value, topic);
  return to ? [{ label, to }] : [];
}));
const shortcuts = computed(() => [
  { name: "历年赛事", description: "查赛站和资料", to: archive.value,
    icon: "M7 3h10a2 2 0 0 1 2 2v16l-7-4-7 4V5a2 2 0 0 1 2-2ZM9 9h6" },
  { name: "竞赛技巧", description: "查方法与经验", to: zoneRoute(competitionZoneNav.value, "tricks"),
    icon: "M9 18h6M10 21h4M9 15c0-3-4-3-4-7a7 7 0 0 1 14 0c0 4-4 4-4 7H9Zm3-1v-4m-2-2 2 2 2-2" },
  { name: "高校校队", description: "看各校调研", to: { name: "school-surveys" },
    icon: "M2 9l10-6 10 6-10 6L2 9Zm4 3v5l6 4 6-4v-5M22 9v7" },
  { name: "每日讨论", description: "看看队友怎么想", to: { name: "pulse-discussions" },
    icon: "M20 14a3 3 0 0 1-3 3h-7l-6 4V6a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3ZM8 8h8m-8 4h5" },
].filter((item) => item.to));

function updateReading(event?: StorageEvent) {
  if (!event?.key || event.key === readingKey(auth.user?.id)) resume.value = lastReading(auth.user?.id);
  if (!event?.key || event.key === guestProgressKey) savedContests.value = readGuestProgress().length;
}
watch(() => auth.user?.id, () => updateReading(), { immediate: true });

function forget() {
  resume.value = null;
  try { localStorage.removeItem(readingKey(auth.user?.id)); } catch { /* No storage */ }
}

async function loadOverview() {
  if (controller) controller.abort();
  const task = new AbortController();
  controller = task;
  loading.value = !events.value.length;
  failure.value = false;
  try {
    const { data } = await api.get("/training/overview/", { signal: task.signal });
    if (task.signal.aborted) return;
    guides.value = Array.isArray(data?.guides) ? data.guides : [];
    schedule.value = (Array.isArray(data?.upcoming) ? data.upcoming : [])
      .filter((item: Contest) => Date.parse(item.end_time) > Date.now() && Number.isFinite(Date.parse(item.start_time))).slice(0, 3);
  } catch {
    if (!task.signal.aborted) failure.value = true;
  } finally {
    if (controller === task && !task.signal.aborted) {
      loading.value = false;
      controller = undefined;
    }
  }
}

watch(tick, (now, previous) => {
  if (controller || failure.value) return;
  const expired = schedule.value.some((item) => {
    const end = Date.parse(item.end_time);
    return previous < end && end <= now;
  });
  if (expired || getShanghaiDateKey(new Date(previous)) !== today.value) loadOverview();
});

onMounted(() => {
  window.addEventListener("storage", updateReading);
  loadOverview();
});
onBeforeUnmount(() => {
  window.removeEventListener("storage", updateReading);
  controller?.abort();
});
</script>

<style scoped>
.knowledge-desk { display: grid; gap: 18px; }
.knowledge-main { display: grid; grid-template-columns: minmax(0, 1.56fr) minmax(340px, 1fr); gap: 20px; }
.start {
  position: relative;
  display: flex;
  align-items: center;
  overflow: hidden;
  padding: clamp(26px, 2.65vw, 42px);
  background: radial-gradient(ellipse at 85% 42%, #166461 0, transparent 55%), linear-gradient(117deg, #0b303c, #0c4c49);
  border-radius: var(--radius-lg);
  color: #fff;
}
.start-content { position: relative; z-index: 1; width: min(65%, 480px); min-width: 0; }
.eyebrow { display: flex; align-items: center; gap: 10px; margin: 0 0 13px; color: #98e6ce; font: 700 14px/1.4 system-ui,sans-serif; letter-spacing: .14em; }
.eyebrow i { width: 4px; height: 4px; border-radius: 50%; background: currentColor; }
.start h1 { color: white; font-size: clamp(29px, 3vw, 45px); line-height: 1.25; letter-spacing: -.02em; white-space: nowrap; }
.wiki-art { position: absolute; width: 38%; right: -.5%; top: 50%; transform: translateY(-50%); }
.start .intro { margin: 12px 0 23px; color: #daf1e9; font-size: 15px; line-height: 1.6; text-wrap: pretty; }
.start form { display: flex; align-items: center; gap: 8px; padding: 6px 6px 6px 15px; border-radius: 12px; background: #fff; color: #496260; }
.start form:focus-within { outline: 3px solid #f6ce72; outline-offset: 3px; }
.start form svg { flex-shrink: 0; }
.start input { color: #14263d; width: 0; min-width: 0; flex: 1; min-height: 34px; border: none; padding: 0; background: transparent; font: inherit; font-size: 15px; outline: none; }
.start input::placeholder { color: #536976; opacity: 1; }
.start form button { flex: none; min-height: 40px; padding: 0 19px; border: 0; border-radius: 8px; background: #066954; color: #fff; font: inherit; font-weight: 600; cursor: pointer; }
.start form button:hover { background: #004e42; }
.start :focus-visible:not(input) { outline: 3px solid #fbd26c; outline-offset: 3px; }
.reading-links { display: flex; flex-wrap: wrap; gap: 6px 17px; margin-top: 13px; }
.reading-links a { display: inline-flex; align-items: center; min-height: 32px; color: #d7efe9; font-size: 14px; text-decoration: underline; text-decoration-color: #7abca8; text-underline-offset: .3em; white-space: nowrap; }
.reading-links a:hover { color: #fff; text-decoration-color: #fff; }
.reading-links a:first-child { color: #fff; font-weight: 700; }
.support { scroll-margin-top: 96px; position: relative; isolation: isolate; overflow: hidden; display: flex; align-items: center; gap: 18px; border-radius: var(--radius-lg); padding: 20px clamp(20px, 2.6vw, 36px); color: #fff; background: linear-gradient(108deg,#111d30 0%,#182940 58%,#20384d 100%); }
.support-stars { position: absolute; top: 50%; right: 22%; transform: translateY(-50%); z-index: -1; }
.support-icon { flex: none; display: grid; place-items: center; width: 48px; height: 48px; color: #ffda77; background: #ffffff0d; border: 1px solid #ffffff38; border-radius: 14px; }
.support-copy { flex: 1; min-width: 0; }
.support-copy h2 { margin: 0; font-size: 21px; color: #fff; letter-spacing: .005em; }
.support-copy p { margin: 5px 0 0; color: #d0dcef; font-size: 14px; line-height: 1.7; }
.star-link { display: inline-flex; align-items: center; flex: none; justify-content: center; gap: 9px; color: #302408; padding: 12px 22px; min-height: 48px; background: #ffda72; border-radius: 10px; font-weight: 750; text-decoration: none; white-space: nowrap; font-size: 16px; }
.star-link:hover { color: #171b21; background: #ffe69c; }
.star-link:focus-visible { outline: 3px solid white; outline-offset: 4px; }
.star-link span { font-size: 18px; line-height: 1; }
@media (max-width: 1090px) { .support-stars { display: none; } }
.upcoming, .task-list, .resume { border-radius: var(--radius-lg); background: var(--surface); border: 1px solid var(--panel-border); }
.upcoming { padding: 23px 25px 18px; display: flex; flex-direction: column; min-width: 0; }
.upcoming header { display: flex; gap: 10px; justify-content: space-between; align-items: center; }
.upcoming h2 { font-size: 21px; margin: 0; }
.upcoming header a, .schedule-state a { font-size: 14px; color: var(--accent); font-weight: 600; }
.agenda { list-style: none; margin: 7px 0; padding: 0; display: grid; align-content: stretch; flex: 1; }
/* One two-line contest title is common on the desktop home grid. */
@media (min-width: 831px) {
  .upcoming { min-height: 341px; }
}
.agenda-live { --time-width: 68px; }
.agenda li { display: grid; grid-template-columns: minmax(var(--time-width, 52px), max-content) minmax(0,1fr) auto; align-items: center; gap: 13px; padding: 12px 0; }
.agenda li + li { border-top: 1px solid var(--hairline); }
.agenda time, .event-title { display: grid; gap: 3px; }
.agenda time { font-variant-numeric: tabular-nums; font-size: 14px; text-align: center; color: var(--text-strong); white-space: nowrap; }
.agenda time .live { color: var(--accent); }
.agenda time span, .event-title span, .timezone { font-size: 13px; color: var(--muted); }
.event-title a, .event-title strong { color: var(--text-strong); font-size: 15px; line-height: 1.45; font-weight: 650; overflow-wrap: anywhere; }
.event-title a:hover { color: var(--accent); text-decoration: underline; }
.schedule-state { display: grid; align-content: center; justify-items: start; gap: 10px; min-height: 145px; flex: 1; color: var(--text-soft); }
.timezone { margin: 0; }
.resume { display: flex; flex-wrap: wrap; gap: 10px 28px; padding: 12px 20px; align-items: center; }
.resume-line { flex: 1 1 280px; display: flex; align-items: center; min-width: 0; gap: 12px; }
.saved-link {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  min-height: 36px;
  font-size: 14px;
  font-weight: 650;
  color: var(--link);
}
.saved-link:hover { text-decoration: underline; }
.resume-line span { color: var(--muted); flex: none; font-size: 13px; }
.resume-line a { color: var(--accent); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
.resume-line a:hover { text-decoration: underline; }
.forget, .retry { border: 0; font-size: 15px; background: none; padding: 4px 7px; color: var(--text-soft); cursor: pointer; }
.forget { font-size: 20px; }
.task-list { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); padding: 16px 12px; }
.shortcut { display: flex; align-items: center; padding: 8px clamp(14px, 2.3vw, 34px); gap: 14px; color: var(--text-strong); border-radius: 10px; }
.shortcut:hover { background: var(--surface-soft); color: var(--accent); }
.shortcut-icon { display: grid; place-items: center; width: 44px; height: 44px; flex: none; border-radius: 12px; color: var(--accent); background: var(--accent-soft); }
.shortcut strong, .shortcut small { display: block; }
.shortcut strong { font-size: 17px; }
.shortcut small { color: var(--muted); margin-top: 3px; font-size: 13px; }
@media (max-width: 1050px) {
  .knowledge-main { gap: 14px; grid-template-columns: minmax(0,1.35fr) minmax(320px,1fr); }
  .upcoming { padding: 20px 16px 16px; }
  .start-content { width: 67%; }
  .wiki-art { width: 35%; right: 0; }
  .shortcut { padding: 8px 10px; gap: 10px; }
}
@media (max-width: 830px) {
  .knowledge-desk { gap: 14px; }
  .knowledge-main { display: contents; }
  .start { order: 1; }
  .support { order: 2; }
  .resume { order: 3; padding: 10px 14px; }
  .task-list { order: 4; grid-template-columns: repeat(2, minmax(0, 1fr)); padding: 8px; gap: 5px; }
  .upcoming { order: 5; }
  .shortcut { min-height: 62px; }
  .wiki-art { width: min(35%, 260px); }
  .start-content { width: 67%; }
}
@media (max-width: 540px) {
  .start { padding: 21px; }
  .shortcut { padding: 8px 6px; gap: 8px; }
  .shortcut strong { font-size: 15px; }
  .shortcut small { font-size: 12px; }
  .shortcut-icon { width: 34px; height: 36px; border-radius: 9px; }
  .shortcut-icon svg { width: 20px; }
  .upcoming h2 { font-size: 19px; }
  .agenda li { gap: 9px; }
}
@media (max-width: 360px) {
  .start { padding: 17px; }
  .shortcut { padding-inline: 3px; gap: 6px; }
  .shortcut-icon { width: 28px; height: 32px; }
}
@media (max-width: 680px) {
  .support { flex-wrap: wrap; gap: 12px; padding: 18px 20px; }
  .support-icon { display: none; }
  .support-copy { flex-basis: 100%; }
  .support-copy h2 { font-size: 18px; }
  .support-copy p { font-size: 13px; }
  .star-link { width: 100%; padding: 9px 12px; min-height: 44px; font-size: 15px; }
  .start-content { width: 100%; }
  .start h1 { font-size: clamp(23px,6.6vw,33px); }
  .wiki-art { width: clamp(82px,26vw,144px); top: 4px; right: 8px; transform: none; }
  .start .intro { font-size: 14px; margin: 12px 0 18px; width: 74%; }
  .eyebrow { font-size: 12px; margin-bottom: 9px; }
  .reading-links { gap: 3px 12px; margin-top: 11px; justify-content: space-between; }
  .reading-links a { font-size: 13px; }
  .start form { padding: 5px 5px 5px 11px; gap: 6px; }
  .start form button { padding: 0 15px; font-size: 14px; }
  .start input { font-size: 16px; }
  .start input::placeholder { font-size: 13px; }
}
@media(max-width: 370px) {
  .start form svg { display: none; }
  .reading-links { gap: 2px 10px; }
  .reading-links a { font-size: 12px; }
  .wiki-art { right: 3px; width: 76px; }
}
</style>
