<template>
  <section class="manager-stack">
    <header class="section-head">
      <div>
        <h2>网站访问量</h2>
        <p class="meta">全站访问量包含年度回顾。打开或刷新回顾页计一次，回顾内翻页不重复计数。</p>
      </div>
      <UButton variant="outline" color="neutral" class="btn" type="button" :disabled="loading" @click="loadStats">
        {{ loading ? "刷新中..." : "刷新访问量" }}
      </UButton>
    </header>

    <div v-if="report?.replay" class="visit-scopes" role="group" aria-label="访问量统计范围">
      <UButton variant="ghost" color="neutral" type="button" :aria-pressed="scope === 'site'" @click="scope = 'site'">全站</UButton>
      <UButton variant="ghost" color="neutral" type="button" :aria-pressed="scope === 'replay'" @click="scope = 'replay'">年度回顾</UButton>
    </div>
    <p v-if="scope === 'replay'" class="meta">年度回顾从接入统计时开始计数，不含此前的访问。</p>
    <div v-if="loading && !stats" class="loading-box">
      <SkeletonBlock :lines="4" :line-height="20" label="正在加载访问统计" />
    </div>
    <template v-else>
      <div v-if="stats" class="summary-grid">
        <div class="summary-item">
          <strong>{{ formatCount(stats.today) }}</strong>
          <span>今日访问量</span>
        </div>
        <div class="summary-item">
          <strong>{{ formatCount(stats.week) }}</strong>
          <span>本周访问量</span>
        </div>
        <div class="summary-item">
          <strong>{{ formatCount(stats.month) }}</strong>
          <span>本月访问量</span>
        </div>
        <div class="summary-item summary-item--accent">
          <strong>{{ formatCount(stats.total) }}</strong>
          <span>累计访问量</span>
        </div>
      </div>

      <p v-if="report?.generated_at" class="meta">统计生成时间：{{ formatDateTime(report.generated_at) }}</p>

      <div v-if="stats?.recent_days?.length" class="trend-card">
        <div class="trend-head">
          <strong>近 7 日访问量</strong>
          <span class="meta">按自然日聚合</span>
        </div>
        <div class="trend-list">
          <div v-for="item in stats.recent_days" :key="item.date" class="trend-row">
            <span class="trend-date">{{ item.date }}</span>
            <div class="bar-track">
              <div class="bar-fill" :style="{ width: `${barPercent(item.page_views)}%` }"></div>
            </div>
            <strong class="tabular-nums">{{ formatCount(item.page_views) }}</strong>
          </div>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";

import SkeletonBlock from "../SkeletonBlock.vue";

import api from "../../services/api";
import { useUiStore } from "../../stores/ui";

const ui = useUiStore();
const loading = ref(false);
const report = ref(null);
const scope = ref("site");
const stats = computed(() => scope.value === "replay" ? report.value?.replay : report.value);

const maxRecentDayViews = computed(() => {
  const rows = Array.isArray(stats.value?.recent_days) ? stats.value.recent_days : [];
  return Math.max(...rows.map((item) => Number(item.page_views) || 0), 1);
});

function getErrorText(error, fallback = "操作失败") {
  const payload = error?.response?.data;
  if (!payload) return error?.message || fallback;
  if (typeof payload === "string") return payload;
  if (typeof payload.detail === "string") return payload.detail;
  return fallback;
}

async function loadStats() {
  loading.value = true;
  try {
    const { data } = await api.get("/site-visits/stats/");
    if (!data?.replay) scope.value = "site";
    report.value = data;
  } catch (error) {
    ui.error(getErrorText(error, "访问量统计加载失败"));
  } finally {
    loading.value = false;
  }
}

function formatCount(value) {
  return new Intl.NumberFormat("zh-CN").format(Number(value || 0));
}

function formatDateTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleString("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function barPercent(value) {
  const max = Number(maxRecentDayViews.value || 1);
  const current = Number(value || 0);
  if (max <= 0 || current <= 0) return 0;
  return Math.max(8, Math.min(100, Math.round((current / max) * 100)));
}

onMounted(() => {
  loadStats();
});
</script>

<style scoped>
.manager-stack {
  display: grid;
  gap: 12px;
}

.section-head {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: start;
  justify-content: space-between;
}

.visit-scopes {
  display: inline-flex;
  justify-self: start;
  padding: 4px;
  gap: 4px;
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-lg);
  background: var(--ui-bg-muted);
}

.visit-scopes button {
  padding: 7px 16px;
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--ui-text-muted);
  font: inherit;
  cursor: pointer;
}

.visit-scopes button[aria-pressed="true"] {
  background: var(--ui-bg);
  box-shadow: var(--shadow-sm);
  color: var(--ui-primary);
  font-weight: 700;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.summary-item {
  display: grid;
  gap: 6px;
  padding: 16px;
  border-radius: var(--radius-xl);
  border: 1px solid var(--ui-border);
  background: var(--ui-bg-muted);
}

.summary-item strong {
  font-size: 28px;
  line-height: 1;
}

.summary-item span {
  color: var(--ui-text-muted);
}

.summary-item--accent {
  background: color-mix(in srgb, var(--ui-primary) 10%, var(--ui-bg-muted));
}

.trend-card {
  display: grid;
  gap: 12px;
  padding: 16px;
  border-radius: var(--radius-xl);
  border: 1px solid var(--ui-border);
  background: var(--ui-bg-muted);
}

.trend-head {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  align-items: center;
}

.trend-list {
  display: grid;
  gap: 10px;
}

.trend-row {
  display: grid;
  grid-template-columns: 110px minmax(0, 1fr) auto;
  gap: 10px;
  align-items: center;
}

.trend-date {
  color: var(--ui-text-muted);
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}

.tabular-nums {
  font-variant-numeric: tabular-nums;
}

.bar-track {
  position: relative;
  overflow: hidden;
  height: 10px;
  border-radius: 999px;
  background: var(--ui-bg);
  border: 1px solid var(--ui-border);
}

.bar-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--ui-primary), color-mix(in srgb, var(--ui-primary) 65%, white));
  transition: width var(--dur-base) var(--ease-out);
}

@media (prefers-reduced-motion: reduce) {
  .bar-fill {
    transition: none;
  }
}

.meta {
  margin: 0;
  color: var(--ui-text-muted);
}

@media (max-width: 960px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }

  .trend-row {
    grid-template-columns: 1fr;
  }
}
</style>
