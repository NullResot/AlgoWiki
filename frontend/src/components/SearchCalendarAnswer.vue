<template>
  <section class="calendar-answer" aria-labelledby="calendar-answer-title">
    <header>
      <h2 id="calendar-answer-title">线上赛历</h2>
      <span>北京时间</span>
    </header>
    <p v-if="answer.notice" role="status">{{ answer.notice }}</p>
    <article v-for="row in rows" :key="row.id" class="event-row">
      <time :datetime="row.start_time" class="event-time">
        <span>{{ row.period.day }}</span>
        <strong>{{ row.period.hours }}</strong>
      </time>
      <div class="event-summary">
        <span v-if="row.label" class="event-site">{{ row.label }}</span>
        <strong>{{ row.title }}</strong>
      </div>
      <div class="event-actions">
        <RouterLink class="open-event" :to="row.url" :aria-label="'查看这场比赛，' + row.title">
          查看这场比赛 <span aria-hidden="true">→</span>
        </RouterLink>
        <CalendarDownload v-if="!row.finished" :event="row.download" />
      </div>
    </article>
    <RouterLink v-if="!rows.length" :to="answer.url" class="open-event">查看全部赛历 →</RouterLink>
    <small v-else>如有改期，请以赛事官网的最新通知为准。</small>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import CalendarDownload from "./training/CalendarDownload.vue";
import { calendarPeriod } from "../utils/contestCalendar";

const props = defineProps({ answer: { type: Object, required: true } });
const tick = ref(Date.now());
let timer;
const rows = computed(() => props.answer.events.map(row => {
  const finished = tick.value >= Date.parse(row.end_time);
  const state = finished ? "已结束" : tick.value >= Date.parse(row.start_time) ? "进行中" : "";
  const site = row.title.startsWith(row.site) ? "" : row.site;
  return {
    ...row, finished,
    label: [site, state].filter(Boolean).join(" · "),
    period: calendarPeriod(row, tick.value),
    download: { ...row, url: row.official_url, source_site_label: row.site },
  };
}));
function refreshTime() {
  if (!document.hidden) tick.value = Date.now();
}
onMounted(() => {
  timer = window.setInterval(refreshTime, 30000);
  document.addEventListener("visibilitychange", refreshTime);
});
onBeforeUnmount(() => {
  window.clearInterval(timer);
  document.removeEventListener("visibilitychange", refreshTime);
});
</script>

<style scoped>
.calendar-answer {
  display: grid; gap: 12px; min-width: 0;
  padding: clamp(14px, 2.4vw, 24px);
  background: var(--surface);
  border: 1px solid var(--hairline); border-left: 4px solid var(--accent); border-radius: var(--radius-md);
  color: var(--text-strong);
}
header { display: flex; align-items: baseline; gap: 12px; }
header span, small, .event-site { color: var(--text-soft); font-size: 14px; }
h2, p { margin: 0; }
h2 { font-size: 19px; }
p { line-height: 1.7; }
.event-row {
  position: relative;
  display: grid; grid-template-columns: minmax(164px, max-content) minmax(0, 1fr) auto;
  gap: 16px; align-items: center;
  border-top: 1px solid var(--hairline); padding-block: 13px 4px; color: inherit;
}
.event-summary, time { display: grid; gap: 3px; overflow-wrap: anywhere; }
time { color: var(--accent); font-weight: 650; font-variant-numeric: tabular-nums; font-size: 15px; }
time strong { font-size: clamp(18px, 2vw, 23px); }
.event-summary strong { font-size: 16px; line-height: 1.55; }
.event-actions { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.event-actions .calendar-save { position: relative; min-height: 40px; }
.open-event { display: inline-flex; align-items: center; gap: 4px; min-height: 40px; color: var(--link); font-size: 14px; font-weight: 650; }
.event-actions .open-event::after { content: ""; position: absolute; inset: 0; }
.event-row:hover .open-event, .open-event:hover { text-decoration: underline; text-underline-offset: 3px; }
small { line-height: 1.6; font-size: 13px; }
@media (max-width: 900px) {
  .event-row { grid-template-columns: minmax(0, 1fr); gap: 9px; }
  time strong { font-size: 21px; }
  time { gap: 0; }
}
</style>
