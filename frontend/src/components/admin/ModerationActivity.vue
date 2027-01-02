<template>
  <section class="review-log" aria-label="审核记录与重试队列">
    <div class="overview">
      <header class="row">
        <h2>处理结果</h2>
        <div class="periods" role="group" aria-label="结果统计时段">
          <button v-for="period in periods" :key="period.id" type="button"
            :aria-pressed="period.id === windowName" @click="windowName = period.id">{{ period.name }}</button>
        </div>
      </header>
      <p v-if="statsError" role="alert" class="message">
        统计未能加载。
        <button class="btn btn-mini" type="button" @click="loadStats">重试统计</button>
      </p>
      <template v-else-if="totals">
        <dl class="results" aria-live="polite">
          <div v-for="item in fields" :key="item.id">
            <dt>{{ item.title }}</dt><dd>{{ count(totals[item.id]) }}</dd>
          </div>
        </dl>
        <details class="definitions">
          <summary>共 {{ count(totals.total) }} 条审核记录 · {{ count(totals.tokens) }} Token</summary>
          <p>同一内容重试会生成多条记录。通过、驳回只统计审核结果已生效的记录。转人工反映当时的处理方式，最新状态请看对应审核列表。</p>
          <p>本时段记录了 {{ count(totals.errors) }} 次审核异常，其中可能包含后来已重试的记录。</p>
        </details>
      </template>
      <p v-else role="status" class="meta">正在读取处理结果…</p>
    </div>

    <section v-if="stats?.queue" class="queue" aria-label="当前重试队列">
      <h3>当前重试队列</h3>
      <div class="queue-buttons">
        <button v-for="item in queues" :key="item.id" type="button"
          :aria-pressed="isQueueSelected(item.id)" @click="filterQueue(item.id)">
          {{ item.label }}<strong>{{ count(stats.queue[item.id]) }}</strong>
        </button>
      </div>
      <p class="meta">已到期的任务也包含在等待重试中。点数字查看记录。</p>
    </section>

    <section class="records" aria-labelledby="moderation-records-title">
      <header class="row">
        <h3 id="moderation-records-title" ref="title" tabindex="-1">审核记录</h3>
        <div class="row">
          <button v-if="hasFilter" type="button" class="btn btn-mini" @click="resetFilters">清除筛选</button>
          <button type="button" class="btn btn-mini" :aria-expanded="filtersOpen"
            aria-controls="moderation-filters" @click="filtersOpen = !filtersOpen">
            {{ filtersOpen ? "收起筛选" : "筛选记录" }}
          </button>
        </div>
      </header>
      <p v-if="appliedLabel && !filtersOpen" class="meta">正在查看　{{ appliedLabel }}</p>
      <form v-show="filtersOpen" id="moderation-filters" class="filters" @submit.prevent="applyFilters">
        <label>
          <span>内容类型</span>
          <select v-model="filters.target" class="select" @change="applyFilters">
            <option value="">全部类型</option>
            <option v-for="(target, key) in reviewTargets" :key="key" :value="key">{{ target[0] }}</option>
          </select>
        </label>
        <label>
          <span>处理状态</span>
          <select v-model="filters.handling" class="select" @change="applyFilters">
            <option value="">全部状态</option>
            <option v-for="item in queues" :key="item.id" :value="item.id">{{ item.label }}</option>
            <option value="applied">已生效</option>
            <option value="pending_review">转人工</option>
            <option value="skipped">已跳过</option>
          </select>
        </label>
        <label>
          <span>审核建议</span>
          <select v-model="filters.decision" class="select" @change="applyFilters">
            <option value="">全部建议</option>
            <option v-for="(label, key) in decisionLabels" :key="key" :value="key">{{ label }}</option>
          </select>
        </label>
        <label>
          <span>提交人</span>
          <input v-model.trim="filters.author" class="input" maxlength="100" placeholder="用户名或编号" />
        </label>
        <button type="submit" class="btn btn-accent" :disabled="loading">筛选</button>
      </form>
      <p v-if="loading" role="status" class="message">正在读取记录…</p>
      <p v-else-if="recordsError" role="alert" class="message">
        记录未能加载。
        <button class="btn btn-mini" type="button" @click="loadRecords(page)">重试记录</button>
      </p>
      <p v-else-if="!records.length" role="status" class="message">
        {{ hasFilter ? "没有符合这些条件的记录。" : "目前没有审核记录。" }}
      </p>
      <template v-else>
        <article v-for="record in records" :key="record.id" class="record">
          <div>
            <h4>{{ reviewTargets[record.target_type]?.[0] || record.target_type_label }} #{{ record.target_id }}</h4>
            <p class="meta">{{ formatDateTime(record.created_at) }} · {{ record.author?.username || "无署名" }}</p>
          </div>
          <div class="outcome">
            <strong :class="{ applied: record.status === 'applied' }">{{ handlingLabel(record) }}</strong>
            <span class="meta">建议　{{ decisionLabels[record.decision] || "未提供" }}</span>
          </div>
          <div class="reason">
            <p>{{ record.summary || "没有审核说明" }}</p>
            <p v-if="record.retry_state === 'queued' && record.next_retry_at" class="meta">
              计划重试　{{ formatDateTime(record.next_retry_at) }}
            </p>
            <details>
              <summary>记录详情</summary>
              <p>风险　{{ riskLabels[record.risk_level] || "未标记" }}　耗时 {{ record.response_ms }} 毫秒</p>
              <p>已记录 {{ count(record.total_tokens) }} Token　失败次数 {{ count(record.attempt_count) }}</p>
              <p v-if="record.last_attempt_at">最近尝试　{{ formatDateTime(record.last_attempt_at) }}</p>
              <p v-if="record.error_message">{{ errorText(record) }}</p>
            </details>
          </div>
          <RouterLink v-if="record.status === 'pending_review' && reviewTargets[record.target_type]?.[1]"
            :to="reviewTargets[record.target_type][1]" class="review-link">查看审核列表 →</RouterLink>
        </article>
        <nav v-if="hasNext || page > 1" aria-label="审核记录分页" class="pages">
          <button type="button" class="btn" :disabled="page === 1" @click="turn(page - 1)">上一页</button>
          <span>第 {{ page }} 页</span>
          <button type="button" class="btn" :disabled="!hasNext" @click="turn(page + 1)">下一页</button>
        </nav>
      </template>
    </section>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref } from "vue";
import { useRequestControllers } from "../../composables/useRequestControllers";
import api from "../../services/api";
import { formatDateTime } from "../../utils/format";
import { decisionLabels, handlingLabel, moderationParams, reviewTargets } from "../../utils/moderationActivity";
import { goToReadingTarget } from "../../utils/motion";

const requests = useRequestControllers();
const periods = [{ id: "last_24h", name: "近 24 小时" }, { id: "last_7d", name: "近 7 天" }];
const fields = [
  { id: "applied_approved", title: "已通过" }, { id: "applied_rejected", title: "已驳回" },
  { id: "referred", title: "转人工" }, { id: "skipped", title: "已跳过" },
];
const queues = [
  { id: "queued", label: "等待重试" }, { id: "due", label: "已到期" }, { id: "processing", label: "处理中" },
];
const riskLabels = { safe: "安全", suspicious: "疑似", reject: "违规", error: "未判定" };
const emptyFilters = { target: "", decision: "", handling: "", author: "" };
const filters = reactive({ ...emptyFilters });
const filtersOpen = ref(false);
const appliedFilters = ref({ ...emptyFilters });
const appliedLabel = computed(() => {
  const { target, decision, handling, author } = appliedFilters.value;
  const label = queues.find((item) => item.id === handling)?.label ||
    ({ applied: "已生效", pending_review: "转人工", skipped: "已跳过" })[handling];
  return [reviewTargets[target]?.[0], label, decisionLabels[decision], author].filter(Boolean).join(" · ");
});
const hasFilter = computed(() => Object.values(filters).some(Boolean) || Object.values(appliedFilters.value).some(Boolean));
const stats = ref(null);
const statsError = ref(false);
const windowName = ref(periods[0].id);
const totals = computed(() => stats.value?.[windowName.value]);
const records = ref([]);
const page = ref(1);
const hasNext = ref(false);
const title = ref(null);
const loading = ref(true);
const recordsError = ref(false);
const count = (n) => n == null ? "—" : n.toLocaleString("zh-CN");

function errorText(record) {
  return ({
    "Superseded by retry record.": "已生成新的重试记录。",
    "Target is no longer pending review.": "目标已经处理。",
    "Target is missing or no longer pending review.": "原内容已删除或已处理。",
    "Target content changed after this review was queued.": "内容已变更，旧审核结果已跳过。",
    "Target changed during moderation.": "审核期间内容已变更。",
    "Moderation processing interrupted.": "上次审核中断，未重新发送内容。",
    "Review already handed off.": "已交给人工复核，迟到的结果没有生效。",
    "Review exceeded processing deadline.": "超过处理时限，迟到的结果没有生效。",
    "missing api key": "尚未配置模型密钥。",
  })[record.error_message] || record.error_message;
}

async function loadStats() {
  const req = requests.replace("stats");
  statsError.value = false;
  try {
    const { data } = await api.get("/ai-moderation-configs/stats/", { signal: req.signal });
    if (requests.isCurrent("stats", req)) stats.value = data;
  } catch {
    if (!requests.isCurrent("stats", req)) return;
    stats.value = null;
    statsError.value = true;
  } finally {
    requests.release("stats", req);
  }
}

async function loadRecords(targetPage = 1) {
  const req = requests.replace("records");
  loading.value = true;
  recordsError.value = false;
  page.value = targetPage;
  try {
    const { data } = await api.get("/ai-moderation-records/", {
      params: moderationParams(appliedFilters.value, targetPage), signal: req.signal,
    });
    if (!requests.isCurrent("records", req)) return;
    const entries = Array.isArray(data) ? data : data?.results;
    if (!Array.isArray(entries)) throw new Error("Invalid response");
    records.value = entries;
    hasNext.value = Boolean(data?.next);
  } catch {
    if (requests.isCurrent("records", req)) recordsError.value = true;
  } finally {
    if (requests.release("records", req)) loading.value = false;
  }
}

function applyFilters() {
  appliedFilters.value = { ...filters };
  return loadRecords();
}

function resetFilters() {
  Object.assign(filters, emptyFilters);
  return applyFilters();
}

function isQueueSelected(id) {
  const state = appliedFilters.value;
  return state.handling === id && !state.target && !state.decision && !state.author;
}

async function filterQueue(id) {
  Object.assign(filters, emptyFilters, { handling: isQueueSelected(id) ? "" : id });
  filtersOpen.value = false;
  await applyFilters();
  await nextTick();
  goToReadingTarget(title.value);
}

async function turn(number) {
  await loadRecords(number);
  await nextTick();
  goToReadingTarget(title.value);
}

function reload() {
  return Promise.all([loadStats(), loadRecords(page.value)]);
}

defineExpose({ reload });
onMounted(reload);
</script>

<style scoped>
.review-log, .overview, .records { display: grid; min-width: 0; gap: 12px; }
h2,h3,h4,p,dl,dd { margin: 0; }
h2,h3 { font-size: 1.03rem; }
h4 { font-size: 0.95rem; }
.row,.pages,.periods { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.row { justify-content: space-between; }
.pages { justify-content: center; padding: 8px 0; }
.periods { background: var(--surface-soft); padding: 3px; border-radius: 9px; gap: 1px; }
.periods button, .queue-buttons button {
  color: var(--text-soft); background: transparent; border: 1px solid transparent;
  font: 500 0.82rem/1.4 var(--font-body); border-radius: 7px; padding: 7px 9px; cursor: pointer;
}
button[aria-pressed="true"] {
  color: var(--text); font-weight: 700; background: var(--surface-strong);
  border-color: var(--hairline-strong); box-shadow: var(--shadow-sm);
}
.results, .queue-buttons { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 10px; }
.results dt, .meta, summary, details, .filters label span { font-size: 0.83rem; color: var(--text-soft); }
.results dd { font-size: clamp(1.2rem, 3vw, 1.6rem); font-weight: 700; font-variant-numeric: tabular-nums; }
summary { line-height: 1.9; cursor: pointer; }
.queue { display: grid; gap: 8px; padding: 12px 0; border-block: 1px solid var(--hairline); }
.queue-buttons { grid-template-columns: repeat(3,minmax(0,1fr)); }
.queue-buttons button {
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  border-color: var(--hairline-strong); padding: 8px 12px;
}
.queue-buttons button:is(:hover,[aria-pressed=true]) { border-color: var(--accent); background: var(--accent-soft); color: var(--text); }
.queue-buttons strong { font-size: 1rem; }
.filters { display: grid; gap: 10px; align-items: end; grid-template-columns: repeat(4,minmax(0,1fr)) auto; }
.filters label { display: grid; gap: 5px; min-width: 0; }
.filters :is(.input,.select,.btn) { min-height: 40px; width: 100%; min-width: 0; padding: 6px 10px; }
.records h3 { scroll-margin-top: 96px; }
.record { display: grid; grid-template-columns: minmax(160px,1.1fr) minmax(100px,.7fr) minmax(150px,2fr) auto;
  gap: 10px; padding: 10px 0; border-top: 1px solid var(--hairline); align-items: start; font-size: 0.89rem;
}
.record > * { min-width: 0; }
.outcome { display: grid; gap: 3px; }
.applied { color: var(--text-strong); }
.record p,details p { line-height: 1.65; }
.record .meta, .record details { margin-top: 3px; }
.review-link { line-height: 1.8; font-weight: 600; text-decoration: underline; text-underline-offset: 3px; }
.message { color: var(--text-soft); font-size: 0.91rem; padding: 12px 0; }
@media (max-width: 900px) {
  .record { grid-template-columns: minmax(0,1fr) auto; padding: 12px 0; }
  .reason,.review-link { grid-column: 1 / -1; }
  .outcome { text-align: end; }
  .filters { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .filters .btn { grid-column: 1 / -1; }
}
@media (max-width: 520px) {
  .review-log, .records { gap: 8px; }
  .queue-buttons { gap: 5px; }
  .queue-buttons button { flex-direction: column; padding: 7px 1px; gap: 2px; }
  .results, .overview, .filters { gap: 8px; }
  .results dt, .queue-buttons button, .meta { font-size: 0.78rem; }
}
</style>
