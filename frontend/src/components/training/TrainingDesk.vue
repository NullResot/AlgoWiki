<template>
  <div class="training-desk">
    <div class="training-main">
      <section class="start" aria-labelledby="training-title">
        <ContestDesk class="training-art" />
        <div class="start-content">
          <h1 id="training-title">今天练什么？</h1>
          <div class="level-options" role="group" aria-label="选择当前训练阶段">
            <button
              v-for="option in choices"
              :key="option.key"
              type="button"
              :aria-pressed="selected === option.key"
              @click="choose(option.key)"
            >{{ option.label }}</button>
          </div>
          <div class="lesson" aria-live="polite">
            <h2>{{ current.title }}</h2>
            <p>{{ current.description }}</p>
          </div>
          <RouterLink class="start-link" :to="current.to">
            {{ current.action }}
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12h16m-6-6 6 6-6 6" /></svg>
          </RouterLink>
        </div>
      </section>

      <section class="upcoming" aria-labelledby="upcoming-title">
        <header>
          <h2 id="upcoming-title">近期线上赛</h2>
          <RouterLink v-if="calendar" :to="calendar">全部赛历</RouterLink>
        </header>
        <div v-if="loading" class="schedule-state" role="status">正在获取比赛时间…</div>
        <div v-else-if="failure" class="schedule-state">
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
          <RouterLink v-if="practice" :to="practice">挑一场往届比赛练习</RouterLink>
        </div>
        <p v-if="events.length" class="timezone">北京时间，点日历图标可保存赛程</p>
      </section>
    </div>

    <section v-if="warmup || resume || pending || progressError || guestCount" class="resume" aria-label="继续上次的训练">
      <div v-if="warmup" class="resume-line">
        <span>上次练习</span>
        <RouterLink :to="starterRoute(warmup.level, warmup.id)">
          {{ warmup.level === "start" ? "入门题单" : "基础训练" }} · {{ warmup.id }}
        </RouterLink>
        <button type="button" class="forget" aria-label="清除上次练习记录" title="清除本机练习记录" @click="forgetWarmup">×</button>
      </div>
      <div v-if="resume" class="resume-line">
        <span>上次阅读</span>
        <RouterLink :to="readingRoute(resume)">{{ resume.title }}</RouterLink>
        <button type="button" class="forget" aria-label="清除上次阅读记录" title="清除本机阅读记录" @click="forget">×</button>
      </div>
      <div v-if="pending" class="resume-line">
        <span>{{ progressLabels[pending.status] }}</span>
        <RouterLink :to="zoneRoute(competitionZoneNav, 'practice', { practice: pending.id, source: pending.source_key })">{{ pending.year }} {{ pending.display_name || pending.short_name }}</RouterLink>
        <RouterLink class="queue" :to="zoneRoute(competitionZoneNav, 'practice', { progress: 'active' })">共 {{ active.length }} 场</RouterLink>
      </div>
      <button v-else-if="progressError" type="button" class="retry" @click="refresh">补题进度未同步，点此重试</button>
      <div v-if="guestCount" class="resume-line">
        <RouterLink to="/profile/learning">从这台设备导入游客进度（{{ guestCount }} 场）</RouterLink>
      </div>
    </section>

    <nav class="task-list" aria-label="常用训练入口">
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
import { RouterLink } from "vue-router";
import { useAuthStore } from "../../stores/auth";
import { useCompetitionZoneNav } from "../../composables/useCompetitionZoneNav";
import { usePracticeProgress } from "../../composables/usePracticeProgress";
import { getShanghaiDateKey } from "../../features/pulse/pulseState";
import { contestTime, contestUrl } from "../../utils/contestCalendar";
import { lastReading, lastWarmup, readingKey, readingRoute, rememberWarmup, progressLabels, stageRoute, starterRoute, zoneRoute } from "../../utils/training";
import api from "../../services/api";
import ContestDesk from "./ContestDesk.vue";
import CalendarDownload from "./CalendarDownload.vue";

type Guide = { id: number; title: string; category: string };
type Contest = {
  id: number; title: string; source_site_label: string; duration_label: string;
  start_time: string; end_time: string; status: string;
};
const auth = useAuthStore();
const { competitionZoneNav } = useCompetitionZoneNav();
const { active, error: progressError, refresh, guestCount } = usePracticeProgress();
const calendar = computed(() => zoneRoute(competitionZoneNav.value, "calendar"));
const practice = computed(() => zoneRoute(competitionZoneNav.value, "practice"));
const pending = computed(() => practice.value && active.value[0]);
const resume = shallowRef<Guide | null>(null);
const warmup = shallowRef<{ level: string; id: string } | null>(null);
const guides = shallowRef<Guide[]>([]);
const events = shallowRef<Contest[]>([]);
const today = ref(getShanghaiDateKey());
const loading = ref(true);
const failure = ref(false);
const selected = ref("start");
const preferenceKey = computed(() => auth.user?.id ? "algowiki_stage_user_" + auth.user.id : "algowiki_stage_guest");
let controller: AbortController | undefined;
let clock: number | undefined;

const choices = computed(() => [
  {
    key: "start", label: "刚入门", title: "从第一道题开始",
    description: "从两个数相加开始。先手算一个样例，再到洛谷提交第一份代码。",
    action: "看入门题单", to: starterRoute("start"),
  },
  {
    key: "basics", label: "会写代码", title: "把学过的语法用起来",
    description: "从计数到模拟，练习怎么处理边界。遇到卡点可以先看一个提示。",
    action: "看基础题单", to: starterRoute("basics"),
  },
  {
    key: "team", label: "组队备赛", title: "挑一场真题，和队友一起练",
    description: "按赛站选题，记录卡住的地方。赛后各自重写一道没做出的题。",
    action: practice.value ? "选一场比赛补题" : "看组队训练建议",
    to: practice.value || stageRoute(guides.value, "team"),
  },
]);
const current = computed(() => choices.value.find((item) => item.key === selected.value) || choices.value[0]);
const shortcuts = computed(() => [
  { name: "历年补题", description: "按年份、赛站找题", to: practice.value,
    icon: "M7 3h10a2 2 0 0 1 2 2v16l-7-4-7 4V5a2 2 0 0 1 2-2ZM9 9l2 2 4-4" },
  { name: "解题技巧", description: "按算法查思路", to: zoneRoute(competitionZoneNav.value, "tricks"),
    icon: "M9 18h6M10 21h4M9 15c0-3-4-3-4-7a7 7 0 0 1 14 0c0 4-4 4-4 7H9Zm3-1v-4m-2-2 2 2 2-2" },
  { name: "每日挑战", description: "做 Codeforces 题", to: { name: "pulse", query: { focus: "challenge" } },
    icon: "M7 3h10v6a5 5 0 0 1-10 0V3ZM7 5H3v2a5 5 0 0 0 5 5m9-7h4v2a5 5 0 0 1-5 5m-4 2v6m-5 1h10" },
  { name: "每日讨论", description: "看看队友怎么想", to: { name: "pulse-discussions" },
    icon: "M20 14a3 3 0 0 1-3 3h-7l-6 4V6a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3ZM8 8h8m-8 4h5" },
].filter((item) => item.to));

function choose(key: string) {
  selected.value = key;
  try { localStorage.setItem(preferenceKey.value, key); } catch { /* Session only */ }
}

watch(preferenceKey, () => {
  resume.value = lastReading(auth.user?.id);
  warmup.value = lastWarmup(auth.user?.id);
  selected.value = "start";
  try {
    const saved = localStorage.getItem(preferenceKey.value);
    if (saved && choices.value.some((item) => item.key === saved)) selected.value = saved;
  } catch { /* Keep the default */ }
}, { immediate: true });

function forgetWarmup() {
  warmup.value = null;
  rememberWarmup(auth.user?.id, null, null);
}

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
    events.value = (Array.isArray(data?.upcoming) ? data.upcoming : [])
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

function checkAgenda() {
  if (document.hidden) return;
  const now = Date.now();
  today.value = getShanghaiDateKey(new Date(now));
  if (controller || failure.value) return;
  const changed = events.value.some((item) =>
    Date.parse(item.end_time) <= now || (item.status === "upcoming" && Date.parse(item.start_time) <= now)
  );
  if (changed) loadOverview();
}

onMounted(() => {
  loadOverview();
  clock = window.setInterval(checkAgenda, 60000);
  document.addEventListener("visibilitychange", checkAgenda);
});
onBeforeUnmount(() => {
  controller?.abort();
  window.clearInterval(clock);
  document.removeEventListener("visibilitychange", checkAgenda);
});
</script>

<style scoped>
.training-desk { display: grid; gap: 18px; }
.training-main { display: grid; grid-template-columns: minmax(0, 1.56fr) minmax(340px, 1fr); gap: 20px; }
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
.start-content { position: relative; z-index: 1; width: 54%; }
.start h1 { color: white; font-size: clamp(32px, 3.1vw, 46px); line-height: 1.2; letter-spacing: -.035em; }
.training-art { position: absolute; width: 45%; right: 1%; top: 50%; transform: translateY(-49%); }
.level-options { display: flex; gap: 5px; align-items: center; width: max-content; max-width: 100%; margin: 22px 0; }
.level-options button {
  background: transparent; border: 1px solid #9acca550; font: inherit; font-size: 14px;
  border-radius: 8px; cursor: pointer; color: #d3eee7; padding: 7px clamp(9px, 1vw, 16px);
  white-space: nowrap; min-height: 38px;
}
.level-options button:hover { background: #ffffff18; }
.level-options button[aria-pressed="true"] { color: #113f3c; background: #c1f4df; border-color: #c1f4df; font-weight: 700; }
.start :focus-visible, .start .start-link:focus-visible { outline: 3px solid #fbd26c; outline-offset: 3px; }
.lesson { min-height: 82px; }
.lesson h2 { line-height: 1.4; margin: 0 0 7px; font-size: clamp(17px, 1.56vw, 21px); color: white; }
.lesson p { margin: 0; line-height: 1.7; color: #cae3e2; font-size: 14px; max-width: 22em; text-wrap: pretty; }
.start-link {
  display: inline-flex; gap: 12px; min-height: 44px; margin-top: 17px; background: #fff;
  border-radius: 9px; padding: 10px 18px; align-items: center; color: #0b4f45;
  font-size: 15px; font-weight: 700; text-decoration: none;
}
.start-link:hover { background: #dff8ed; }
.upcoming, .task-list, .resume { border-radius: var(--radius-lg); background: var(--surface); border: 1px solid var(--panel-border); }
.upcoming { padding: 23px 25px 18px; display: flex; flex-direction: column; min-width: 0; }
.upcoming header { display: flex; gap: 10px; justify-content: space-between; align-items: center; }
.upcoming h2 { font-size: 21px; margin: 0; }
.upcoming header a, .schedule-state a { font-size: 14px; color: var(--accent); font-weight: 600; }
.agenda { list-style: none; margin: 7px 0; padding: 0; display: grid; align-content: stretch; flex: 1; }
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
.resume-line { flex: 1 1 300px; display: flex; align-items: center; min-width: 0; gap: 12px; }
.resume-line span, .queue { color: var(--muted); flex: none; font-size: 13px; }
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
  .training-main { gap: 14px; grid-template-columns: minmax(0,1.35fr) minmax(320px,1fr); }
  .upcoming { padding: 20px 16px 16px; }
  .start-content { width: 60%; }
  .training-art { width: 39%; right: 0; }
  .shortcut { padding: 8px 10px; gap: 10px; }
  .level-options button { font-size: 13px; }
}
@media (max-width: 830px) {
  .training-desk { gap: 14px; }
  .training-main { display: contents; }
  .start { order: 1; }
  .resume { order: 2; padding: 10px 14px; }
  .task-list { order: 3; grid-template-columns: repeat(2, minmax(0, 1fr)); padding: 8px; gap: 5px; }
  .upcoming { order: 4; }
  .shortcut { min-height: 62px; }
  .training-art { width: min(42%, 300px); }
  .start-content { width: 60%; }
  .level-options { margin: 18px 0; }
}
@media (max-width: 540px) {
  .start { padding: 21px; }
  .start h1 { font-size: 28px; }
  .start-content { width: 100%; }
  .training-art { width: 100px; top: 1px; right: 5px; transform: none; }
  .level-options { gap: 6px; margin: 23px 0 18px; }
  .level-options button { min-height: 36px; padding: 6px 12px; }
  .lesson { min-height: 0; }
  .start-link { margin-top: 16px; font-size: 14px; }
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
  .training-art { width: 90px; }
  .level-options button { padding-inline: 9px; }
  .shortcut { padding-inline: 3px; gap: 6px; }
  .shortcut-icon { width: 28px; height: 32px; }
}
</style>
