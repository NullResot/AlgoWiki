<template>
  <section class="starter">
    <nav class="crumb" aria-label="所在位置">
      <RouterLink to="/">训练首页</RouterLink><span aria-hidden="true">/</span>
      <span>{{ track.name }}</span>
    </nav>
    <div class="title-row">
      <h1>{{ track.name }}</h1>
      <RouterLink :to="starterRoute(otherLevel)">{{ level === 'start' ? "会写代码？练基础" : "回入门题单" }} →</RouterLink>
    </div>
    <div class="workspace">
      <nav class="tasks" aria-label="切换练习">
        <RouterLink
          v-for="(item, index) in track.tasks" :key="item.id"
          :to="starterRoute(level, item.id)" :aria-current-value="task === item ? 'step' : 'false'"
        >
          <span class="number">{{ index + 1 }}</span>
          <span><strong>{{ item.skill }}</strong><small>{{ item.id }} · {{ item.title }}</small></span>
        </RouterLink>
      </nav>
      <article :key="task.id" class="exercise" aria-labelledby="exercise-title">
        <p v-if="invalidTask" class="notice" role="status">这道练习已不在当前题单，先从第一题开始。</p>
        <p class="kicker">第 {{ position + 1 }} 题 / 共 {{ track.tasks.length }} 题　·　{{ task.skill }}</p>
        <h2 id="exercise-title">{{ task.title }}</h2>
        <p class="goal">{{ task.goal }}</p>
        <form @submit.prevent="check" class="warm-up" novalidate>
          <label for="answer">
            <strong>动笔前，先手算一下</strong>
            <span>{{ task.question }}</span>
          </label>
          <div class="answer-line">
            <input
              id="answer" class="input" inputmode="numeric" v-model="answer"
              maxlength="12" autocomplete="off" placeholder="填一个整数"
              aria-describedby="feedback" :aria-invalid="result === 'invalid' || result === 'retry'"
              @input="result = ''"
            />
            <button type="submit" class="btn">核对答案</button>
            <button v-if="result !== 'correct'" class="text-button" type="button" :aria-expanded="hint" aria-controls="hint" @click="hint = !hint">
              {{ hint ? "收起提示" : "给点提示" }}
            </button>
          </div>
          <p id="feedback" role="status" :class="{ correct: result === 'correct' }">
            <template v-if="result === 'correct'">算对了。{{ task.explanation }}</template>
            <template v-else-if="result === 'invalid'">请填一个非负整数，只写数字。</template>
            <template v-else-if="result === 'retry'">再算一次试试。可以先看提示，也可以展开思路。</template>
          </p>
          <p id="hint" v-show="hint && result !== 'correct'" class="hint">{{ task.hint }}</p>
          <details v-if="result === 'retry'">
            <summary>看看怎么算</summary>
            <p>{{ task.explanation }}</p>
          </details>
        </form>
        <div class="practice-action">
          <a class="btn btn-accent" :href="'https://www.luogu.com.cn/problem/' + task.id" target="_blank" rel="noopener noreferrer" @click="remember">
            去洛谷做 {{ task.id }} <span aria-hidden="true">↗</span>
          </a>
          <RouterLink v-if="next" :to="starterRoute(level, next.id)">下一题 <span>{{ next.skill }}</span> →</RouterLink>
          <RouterLink v-else-if="level === 'start'" :to="starterRoute('basics')">练一组基础题 →</RouterLink>
          <RouterLink v-else :to="practice || { name: 'home' }">{{ practice ? "挑一场真题" : "回训练首页" }} →</RouterLink>
        </div>
        <p class="footnote">手算只在本页核对。首页会在本机记住这道题。请在洛谷阅读完整题面并提交代码，判题结果以洛谷为准。</p>
      </article>
      <aside class="reading">
        <h2>提交前再试一组</h2>
        <p>{{ task.boundary }}</p>
        <RouterLink :to="guide || { name: 'wiki' }">{{ guide ? "读 Wiki 里的训练建议" : "浏览竞赛 Wiki" }} →</RouterLink>
      </aside>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";
import { starterCheck, starterRoute, starterTracks } from "../content/starterTasks";
import { rememberWarmup, stageRoute, zoneRoute } from "../utils/training";
import { useAuthStore } from "../stores/auth";
import api from "../services/api";

const route = useRoute();
const auth = useAuthStore();
const { competitionZoneNav } = useCompetitionZoneNav();
const practice = computed(() => zoneRoute(competitionZoneNav.value, "practice"));
const level = computed(() => route.params.level === "basics" ? "basics" : "start");
const otherLevel = computed(() => level.value === "start" ? "basics" : "start");
const track = computed(() => starterTracks[level.value]);
const index = computed(() => track.value.tasks.findIndex((item) => item.id === route.query.task));
const invalidTask = computed(() => Boolean(route.query.task) && index.value < 0);
const position = computed(() => Math.max(0, index.value));
const task = computed(() => track.value.tasks[position.value]);
const next = computed(() => track.value.tasks[position.value + 1]);
const answer = ref("");
const result = ref("");
const hint = ref(false);
function remember() {
  rememberWarmup(auth.user?.id, level.value, task.value);
}
function check() {
  result.value = starterCheck(answer.value, task.value);
  if (result.value !== "invalid") remember();
}
watch(task, () => {
  answer.value = "";
  hint.value = false;
  result.value = "";
});

const guides = ref<Array<{id: number; title: string; category: string}>>([]);
const guide = computed(() => {
  const destination = stageRoute(guides.value, level.value);
  return destination?.query?.article ? destination : null;
});
const controller = new AbortController();
onMounted(async () => {
  try {
    const { data } = await api.get("/training/overview/", { signal: controller.signal });
    if (Array.isArray(data?.guides)) guides.value = data.guides;
  } catch { /* The local exercises and general Wiki link stay available. */ }
});
onBeforeUnmount(() => controller.abort());
</script>

<style scoped>
.starter { max-width: 1080px; margin: 0 auto; line-height: 1.65; }
.starter p, .starter h1, .starter h2 { margin: 0; }
.crumb, .title-row, .answer-line, .practice-action { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
.title-row, .practice-action { justify-content: space-between; }
.crumb { color: var(--muted); font-size: 14px; }
.title-row { margin: 13px 0 20px; }
.title-row h1 { font-size: clamp(26px, 3vw, 36px); line-height: 1.25; }
.starter a:not(.btn), .text-button, summary { font-weight: 600; color: var(--accent); }
.starter a:not(.btn):hover, .text-button:hover { text-decoration: underline; }
.workspace { display: grid; grid-template-columns: 280px minmax(0,1fr); gap: 22px 28px; align-items: start; }
.exercise { grid-area: 1 / 2 / 4 / 3; min-width: 0; padding: clamp(24px, 3vw, 40px); background: var(--surface); border: 1px solid var(--panel-border); border-radius: var(--radius-lg); }
.tasks { display: grid; gap: 6px; }
.tasks a { display: flex; gap: 14px; align-items: center; padding: 16px; border-radius: 12px; }
.tasks a:hover { background: var(--surface-soft); }
.tasks a[aria-current="step"] { background: var(--accent-soft); }
.tasks strong, .tasks small { display: block; line-height: 1.5; color: var(--text-strong); }
.tasks small { margin-top: 3px; font-weight: 400; color: var(--text-soft); }
.tasks .number { display: grid; place-items: center; width: 34px; height: 34px; border-radius: 50%; background: var(--surface); border: 1px solid var(--panel-border); }
.tasks a[aria-current="step"] .number { color: var(--accent-contrast); background: var(--accent); border-color: transparent; }
.reading { padding: 20px 16px 0; border-top: 1px solid var(--hairline); font-size: 15px; }
.reading h2 { font-size: 17px; }
.reading p { margin: 10px 0 14px; color: var(--text-soft); }
.kicker { font-weight: 650; color: var(--accent); font-size: 14px; }
.exercise h2 { font-size: clamp(23px, 2.3vw, 30px); margin: 7px 0 10px; line-height: 1.3; }
.goal { color: var(--text-soft); }
.warm-up { background: var(--surface-soft); border-radius: 12px; padding: 22px; margin: 22px 0 26px; border: 1px solid var(--hairline); }
.warm-up label strong, .warm-up label span { display: block; }
.warm-up label strong { font-size: 17px; margin-bottom: 7px; }
.answer-line { margin-top: 15px; }
.answer-line input { width: 154px; max-width: 100%; }
.text-button { background: transparent; border: 0; font: inherit; cursor: pointer; padding: 0 6px; }
summary { cursor: pointer; padding-top: 8px; }
#feedback, .hint, details p { margin-top: 12px; font-size: 15px; }
#feedback:empty { margin: 0; }
#feedback, .notice { color: var(--surface-warning-text); }
#feedback.correct { color: var(--accent); }
.notice { padding-bottom: 12px; }
.starter .footnote { font-size: 13px; color: var(--muted); margin-top: 14px; }
.btn, input, .text-button { min-height: 42px; }
.practice-action .btn { padding: 10px 18px; gap: 10px; }
@media (max-width: 830px) {
  .workspace { grid-template-columns: minmax(0,1fr); gap: 14px; }
  .exercise { grid-area: auto; }
  .tasks { grid-template-columns: repeat(3, minmax(0,1fr)); }
  .tasks a { font-size: 14px; padding: 10px 3px; justify-content: center; gap: 7px; }
  .tasks small { display: none; }
  .tasks .number { width: 23px; height: 23px; font-size: 13px; }
  .reading { padding: 10px; border: 0; }
}
@media (max-width: 500px) {
  .title-row { margin: 8px 0 12px; }
  .title-row a, .practice-action a { font-size: 14px; }
  .tasks, .tasks a { gap: 4px; }
  .tasks a { font-size: 13px; }
  .exercise { padding: 19px 15px; }
  .warm-up { margin: 18px 0; padding: 14px; }
  .answer-line { gap: 6px; }
  .answer-line input { min-width: 96px; width: auto; font-size: 16px; flex: 1 1 110px; padding: 8px; }
  .answer-line .btn { padding: 6px 10px; }
  .text-button { font-size: 14px; }
  .practice-action .btn { padding: 10px 13px; }
  .practice-action a span:not([aria-hidden]) { display: none; }
}
@media (max-width: 360px) {
  .tasks .number { display: none; }
  .tasks a[aria-current="step"] { text-decoration: underline; }
}
</style>
