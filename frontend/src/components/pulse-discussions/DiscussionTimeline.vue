<template>
  <div class="discussion-timeline" lang="zh-CN">
    <RouterLink
      v-for="item in items"
      :key="item.id"
      :to="{ name: 'pulse-discussion-detail', params: { date: item.date } }"
      class="discussion-row"
    >
      <div class="date-rail" aria-hidden="true">
        <span>{{ monthDay(item.date) }}</span>
        <i></i>
      </div>
      <article>
        <div class="row-meta">
          <span>{{ sourceLabel(item.source_type) }}</span>
          <time :datetime="item.date">{{ item.date }}</time>
        </div>
        <h2>{{ item.title }}</h2>
        <p>{{ item.content_md }}</p>
        <footer>
          <span>{{ item.answer_count }} 个回答</span>
          <span v-if="item.last_answer_at">最近回应 {{ formatTime(item.last_answer_at) }}</span>
          <strong>进入讨论</strong>
        </footer>
      </article>
    </RouterLink>
    <div v-if="!items.length" class="empty-state">
      <span>NO SIGNAL</span>
      <h2>还没有匹配的讨论</h2>
      <p>换一个关键词，或提交一个值得在午夜点亮的话题。</p>
    </div>
  </div>
</template>

<script setup>
defineProps({ items: { type: Array, default: () => [] } });

function monthDay(value) {
  const [, month = "", day = ""] = String(value || "").split("-");
  return `${month}.${day}`;
}

function sourceLabel(value) {
  return { hot: "社区热议", admin: "编辑精选", random: "午夜抽题" }[value] || "每日讨论";
}

function formatTime(value) {
  if (!value) return "";
  return new Intl.DateTimeFormat("zh-CN", { month: "short", day: "numeric" }).format(new Date(value));
}
</script>

<style scoped>
.discussion-timeline { display: grid; }
.discussion-row { display: grid; grid-template-columns: 92px minmax(0, 1fr); color: inherit; text-decoration: none; border-radius: var(--radius-2xl); }
.discussion-row:focus-visible { outline: 2px solid var(--ui-primary); outline-offset: 2px; }
.date-rail { position: relative; display: grid; justify-items: center; align-content: start; padding-top: 32px; color: var(--ui-text-highlighted); font: 600 12px/1.2 ui-monospace, monospace; letter-spacing: .08em; font-variant-numeric: tabular-nums; }
.date-rail::after { content: ""; position: absolute; top: 58px; bottom: 0; width: 1px; background: var(--ui-bg); }
.date-rail i { z-index: 1; width: 11px; height: 11px; margin-top: 15px; border: 2px solid var(--ui-border); border-radius: 50%; background: var(--ui-bg); box-shadow: none; }
.discussion-row article { margin-bottom: 16px; padding: 28px 30px 25px; border: 1px solid var(--ui-border); border-radius: var(--radius-2xl); background: var(--ui-bg); box-shadow: none; transition: transform var(--dur-base) var(--ease-out), border-color var(--dur-fast) var(--ease-out), box-shadow var(--dur-base) var(--ease-out); }
.discussion-row:hover article { transform: translate3d(0, -2px, 0); border-color: var(--ui-primary); box-shadow: none; }
.discussion-row:active article { transform: scale(0.992); }
.row-meta, footer { display: flex; align-items: center; gap: 16px; color: var(--ui-text-muted); font-size: 12px; font-variant-numeric: tabular-nums; }
.row-meta span { color: var(--ui-text-muted); letter-spacing: .12em; }
h2 { margin: 13px 0 10px; color: var(--ui-text-highlighted); font: 600 clamp(22px, 2vw, 30px)/1.35 Georgia, "Songti SC", serif; }
p { margin: 0; color: var(--ui-text-muted); font-size: 15px; line-height: 1.8; display: -webkit-box; overflow: hidden; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
footer { margin-top: 22px; padding-top: 17px; border-top: 1px solid var(--ui-border); }
footer strong { margin-left: auto; color: var(--ui-text-highlighted); font-weight: 600; }
.empty-state { margin-left: 92px; padding: 64px 30px; border: 1px dashed var(--ui-border); border-radius: var(--radius-2xl); text-align: center; color: var(--ui-text-highlighted); }
.empty-state span { color: var(--ui-text-highlighted); font: 600 11px ui-monospace, monospace; letter-spacing: .18em; }
.empty-state h2 { margin-bottom: 8px; }
@media (max-width: 700px) { .discussion-row { grid-template-columns: 58px minmax(0,1fr); } .discussion-row article { padding: 22px 19px; } .date-rail { font-size: 11px; } .empty-state { margin-left: 58px; } footer span:nth-child(2) { display: none; } }
@media (prefers-reduced-motion: reduce) {
  .discussion-row article { transition: border-color var(--dur-fast) linear, box-shadow var(--dur-fast) linear; }
  .discussion-row:hover article,
  .discussion-row:active article { transform: none; }
}
</style>
