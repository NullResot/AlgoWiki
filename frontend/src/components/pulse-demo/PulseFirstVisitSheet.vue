<template>
  <section class="pulse-sheet" aria-labelledby="pulse-sheet-title">
    <div class="pulse-sheet__glow" aria-hidden="true"></div>
    <UButton variant="ghost" color="neutral" class="pulse-sheet__close" type="button" aria-label="今天不再自动展开" @click="$emit('close')">×</UButton>
    <div class="pulse-sheet__signal">
      <span class="pulse-sheet__date">{{ displayDate }}</span>
      <span class="pulse-sheet__line"></span>
      <span>00:00 已刷新</span>
    </div>
    <div class="pulse-sheet__copy">
      <span class="pulse-sheet__eyebrow">MIDNIGHT PULSE · LIVE</span>
      <h2 id="pulse-sheet-title">今夜，AlgoWiki 收到三束新信号</h2>
      <p>一个值得争论的问题、一条只属于你的训练轨道，以及全站观点正在形成的星体纹理。</p>
    </div>
    <ol class="pulse-sheet__events">
      <li :class="{ done: isQuestionDone }"><span>01</span><strong>回答今日脑洞</strong><small>点亮知识核心</small></li>
      <li :class="{ done: isChallengeDone }"><span>02</span><strong>完成 A / B 挑战</strong><small>点亮训练轨道</small></li>
      <li :class="{ done: isPollDone }"><span>03</span><strong>投下今日立场</strong><small>写入星体纹理</small></li>
    </ol>
    <div class="pulse-sheet__action">
      <div class="pulse-sheet__progress">
        <strong>{{ progress }}/3</strong>
        <span>今日观测进度</span>
      </div>
      <RouterLink :to="{ name: 'pulse' }" class="pulse-sheet__button" @click="$emit('close')">
        进入午夜脉冲剧场 <span>↗</span>
      </RouterLink>
    </div>
  </section>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";

const props = defineProps({
  progress: { type: Number, default: 0 },
  questionComplete: { type: Boolean, default: null },
  challengeComplete: { type: Boolean, default: null },
  pollComplete: { type: Boolean, default: null },
});
defineEmits(["close"]);

const isQuestionDone = computed(() =>
  props.questionComplete === null ? props.progress > 0 : props.questionComplete,
);
const isChallengeDone = computed(() =>
  props.challengeComplete === null ? props.progress > 1 : props.challengeComplete,
);
const isPollDone = computed(() =>
  props.pollComplete === null ? props.progress > 2 : props.pollComplete,
);

const displayDate = computed(() =>
  new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    weekday: "short",
    timeZone: "Asia/Shanghai",
  }).format(new Date()),
);
</script>

<style scoped>
.pulse-sheet {
  position: relative;
  overflow: hidden;
  display: grid;
  grid-template-columns: minmax(160px, 0.95fr) minmax(0, 1.8fr) auto;
  align-items: center;
  gap: clamp(20px, 3vw, 44px);
  margin: 8px 0 18px;
  padding: clamp(24px, 3vw, 38px);
  border: 1px solid color-mix(in srgb, var(--ui-border) 30%, var(--ui-border));
  border-radius: var(--radius-2xl);
  color: var(--ui-text-highlighted);
  background:
    var(--ui-bg);
  box-shadow: none;
  animation: sheet-arrive 0.55s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}

.pulse-sheet__glow {
  position: absolute;
  width: 350px;
  height: 350px;
  right: -80px;
  top: -200px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(224, 171, 75, 0.2), transparent 66%);
  pointer-events: none;
}

.pulse-sheet__close {
  position: absolute;
  top: 12px;
  right: 14px;
  width: 30px;
  height: 30px;
  border: 0;
  border-radius: 50%;
  color: var(--ui-text-highlighted);
  background: var(--ui-bg);
  font-size: 20px;
  cursor: pointer;
  transition: background-color var(--dur-fast) var(--ease-out), color var(--dur-fast) var(--ease-out), transform var(--dur-fast) var(--ease-out);
}

.pulse-sheet__close:hover {
  color: var(--ui-primary);
  background: var(--ui-bg-accented);
}

.pulse-sheet__close:active {
  transform: scale(0.94);
}

.pulse-sheet__signal { align-self: stretch; display: grid; align-content: center; gap: 10px; color: var(--ui-text-highlighted); font-size: 11px; letter-spacing: 0.16em; text-transform: uppercase; }
.pulse-sheet__date { color: var(--ui-text-highlighted); font: 700 22px/1 Georgia, "Times New Roman", serif; letter-spacing: 0.04em; font-variant-numeric: tabular-nums; }
.pulse-sheet__line { width: 80px; height: 1px; background: var(--ui-bg); }
.pulse-sheet__eyebrow { color: var(--ui-text-highlighted); font-size: 10px; font-weight: 750; letter-spacing: 0.2em; }
.pulse-sheet__copy h2 { max-width: 620px; margin: 8px 0 9px; color: var(--ui-text-highlighted); font: 600 clamp(24px, 2.7vw, 38px)/1.12 Georgia, "Times New Roman", "Songti SC", serif; letter-spacing: -0.025em; }
.pulse-sheet__copy p { max-width: 660px; margin: 0; color: var(--ui-text-muted); font-size: 13px; line-height: 1.75; }

.pulse-sheet__events {
  grid-column: 1 / 3;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.pulse-sheet__events li { display: grid; grid-template-columns: auto 1fr; column-gap: 10px; padding: 12px 14px; border: 1px solid var(--ui-border); border-radius: 13px; background: var(--ui-bg); }
.pulse-sheet__events li > span { grid-row: 1 / 3; color: var(--ui-text-highlighted); font: 700 10px/1.4 Georgia, serif; }
.pulse-sheet__events strong { color: var(--ui-text-highlighted); font-size: 12px; }
.pulse-sheet__events small { color: var(--ui-text-muted); font-size: 11px; margin-top: 2px; }
.pulse-sheet__events li.done { border-color: var(--ui-primary); background: var(--ui-bg-accented); }
.pulse-sheet__events li.done > span { color: var(--ui-primary); }

.pulse-sheet__action { grid-row: 1 / 3; grid-column: 3; display: grid; justify-items: end; gap: 18px; min-width: 210px; }
.pulse-sheet__progress { text-align: right; }
.pulse-sheet__progress strong { display: block; color: var(--ui-text-highlighted); font: 600 32px/1 Georgia, serif; font-variant-numeric: tabular-nums; }
.pulse-sheet__progress span { color: var(--ui-text-highlighted); font-size: 11px; }
.pulse-sheet__button { display: inline-flex; align-items: center; gap: 18px; padding: 13px 17px; border-radius: var(--radius-lg); color: var(--ui-text-highlighted); background: var(--ui-bg-muted); text-decoration: none; font-size: 12px; font-weight: 800; box-shadow: none; transition: background-color var(--dur-fast) var(--ease-out), transform var(--dur-fast) var(--ease-out); }
.pulse-sheet__button:hover { background: var(--ui-bg-accented); transform: translate3d(0, -1px, 0); }
.pulse-sheet__button:active { transform: scale(0.97); }
.pulse-sheet__button:focus-visible,
.pulse-sheet__close:focus-visible { outline: 2px solid var(--ui-primary); outline-offset: 2px; }

@keyframes sheet-arrive { from { opacity: 0; transform: translate3d(0, -14px, 0); } }

@media (max-width: 1080px) {
  .pulse-sheet { grid-template-columns: 1fr; }
  .pulse-sheet__signal { align-self: auto; grid-template-columns: auto 60px auto; align-items: center; justify-content: start; }
  .pulse-sheet__events { grid-column: 1; }
  .pulse-sheet__action { grid-row: auto; grid-column: 1; grid-template-columns: auto 1fr; align-items: center; justify-items: stretch; }
  .pulse-sheet__progress { text-align: left; }
  .pulse-sheet__button { justify-self: end; }
}

@media (max-width: 620px) {
  .pulse-sheet { margin-top: 4px; padding: 24px 18px 18px; border-radius: var(--radius-2xl); gap: 18px; }
  .pulse-sheet__events { grid-template-columns: 1fr; }
  .pulse-sheet__action { grid-template-columns: 1fr; }
  .pulse-sheet__button { width: 100%; justify-content: space-between; }
}

@media (prefers-reduced-motion: reduce) {
  .pulse-sheet { animation: none; }
  .pulse-sheet__button,
  .pulse-sheet__close { transition: background-color var(--dur-fast) linear, color var(--dur-fast) linear; }
  .pulse-sheet__button:hover,
  .pulse-sheet__button:active,
  .pulse-sheet__close:active { transform: none; }
}
</style>
