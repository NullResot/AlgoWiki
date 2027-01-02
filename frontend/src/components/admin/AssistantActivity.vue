<template>
  <section class="activity" aria-labelledby="assistant-activity-title">
    <header>
      <h2 id="assistant-activity-title">回答情况</h2>
      <div class="periods" role="group" aria-label="统计时段">
        <button
          v-for="period in periods"
          :key="period.id"
          type="button"
          :aria-pressed="period.id === windowName"
          @click="windowName = period.id"
        >{{ period.name }}</button>
      </div>
    </header>
    <div v-if="report" aria-live="polite" aria-atomic="true">
      <dl class="assistant-stats-grid">
        <div><dt>请求数</dt><dd>{{ amount(report.requests) }}</dd></div>
        <div><dt>响应成功率</dt><dd>{{ report.rate ?? "—" }}</dd></div>
        <div><dt>已记录 Token</dt><dd>{{ amount(report.tokens) }}</dd></div>
      </dl>
      <p v-if="report.requests === 0" class="meta">这段时间没有收到请求，暂时无法计算成功率。</p>
      <p v-else-if="!report.groups.length" class="meta">此版本的统计暂不支持按回答来源区分。</p>
      <dl v-else class="sources">
        <div v-for="group in report.groups" :key="group.name">
          <dt>{{ group.name }}</dt>
          <dd>{{ amount(group.count) }}<span v-if="group.latency">平均 {{ group.latency }}</span></dd>
        </div>
      </dl>
    </div>
    <details v-if="report">
      <summary>统计口径与用量说明</summary>
      <p>统计当前保留的所有配置，包括停用的配置。成功率表示请求得到正常响应，包含资料不足的提示。回答准确性需要另行核对。</p>
      <p>站内直答使用已有资料。模型回答仅计入成功且有 Token 用量的请求。过去没有标记来源且未记录用量的成功请求列为来源未确认。</p>
      <p>平均耗时按各类请求分别计算。下方的今日额度从北京时间零点开始统计，可能包含处理中的预留额度。实际费用请核对服务商账单。</p>
    </details>
  </section>
</template>

<script setup>
import { computed, ref } from "vue";
import { assistantUsage } from "../../utils/assistantUsage";

const props = defineProps({ totals: { type: Object, required: true } });
const periods = [
  { id: "last_24h", name: "近 24 小时" },
  { id: "last_7d", name: "近 7 天" },
];
const windowName = ref(periods[0].id);
const report = computed(() => assistantUsage(props.totals, windowName.value));
const amount = (n) => n == null ? "—" : n.toLocaleString("zh-CN");
</script>

<style scoped>
.activity {
  display: grid;
  gap: 12px;
  min-width: 0;
}

header, .periods {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

h2 {
  font-size: 1.05rem;
  margin: 0;
}

.periods {
  gap: 2px;
  border-radius: var(--radius-sm);
  padding: 3px;
  background: var(--surface-soft);
}

.periods button {
  color: var(--text-soft);
  padding: 6px 10px;
  min-height: 32px;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  cursor: pointer;
  font: 500 0.84rem/1.4 var(--font-body);
}

.periods button[aria-pressed="true"] {
  background: var(--surface-strong);
  border-color: var(--hairline-strong);
  color: var(--text);
  box-shadow: var(--shadow-sm);
  font-weight: 700;
}

dl {
  display: grid;
  margin: 0;
  font-variant-numeric: tabular-nums;
}

dt, details, dd span {
  color: var(--text-soft);
  font-size: 0.82rem;
}

dd {
  margin: 3px 0 0;
  font-weight: 700;
  overflow-wrap: anywhere;
}

.assistant-stats-grid {
  grid-template-columns: 1fr 1fr 1.2fr;
  gap: 10px;
  padding: 10px 0 14px;
  border-bottom: 1px solid var(--hairline);
}

.assistant-stats-grid dd {
  font-size: clamp(1.125rem, 3vw, 1.65rem);
}

.sources {
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
  padding-top: 12px;
}

dd span {
  display: block;
  font-weight: 400;
  margin-top: 2px;
}

summary {
  cursor: pointer;
  line-height: 1.8;
}

details p {
  line-height: 1.7;
  margin: 6px 0;
}

@media (max-width: 760px) {
  dt, dd span { font-size: 0.77rem; }
  .assistant-stats-grid { gap: 6px; }
  .sources { grid-template-columns: 1fr; gap: 6px; }
  .sources div, .sources dd { display: flex; align-items: baseline; gap: 8px; }
  .sources dd { flex-direction: row-reverse; }
  .sources div { justify-content: space-between; }
  dd, dd span { margin: 0; }
}
</style>
