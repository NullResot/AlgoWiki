<template>
  <section class="manager-stack">
    <header class="section-head">
      <div>
        <h2>删除内容归档</h2>
        <p class="meta">集中查看被删除或隐藏的内容快照，便于追溯与人工核对。</p>
      </div>
      <UButton variant="outline" color="neutral" class="btn" type="button" :disabled="loading" @click="loadArchives(1, false)">
        {{ loading ? "刷新中..." : "刷新归档" }}
      </UButton>
    </header>

    <div class="toolbar toolbar--chips">
      <UButton variant="outline" color="neutral" size="sm"
        v-for="option in typeOptions"
        :key="option.value"
        class="btn btn-mini"
        :class="{ 'btn-accent': filters.target_type === option.value }"
        type="button"
        @click="setTargetType(option.value)"
      >
        {{ option.label }}
      </UButton>
    </div>

    <div class="toolbar">
      <FieldSelect v-model="filters.delete_action" class="select" @change="loadArchives(1, false)"
        :items="[{ label: '全部动作', value: '' }, { label: '内容删除（物理/彻底移除）', value: 'delete' }, { label: '软删 / 隐藏归档（可追溯）', value: 'hide' }]" />
      <UInput variant="none" v-model.trim="filters.search" class="field-shell" :ui="{ base: 'input grow' }" placeholder="搜索标题、内容、原作者或删除者" @keyup.enter="loadArchives(1, false)" />
      <UInput variant="none" v-model.trim="filters.original_author" class="field-shell" :ui="{ base: 'input' }" placeholder="原作者" @keyup.enter="loadArchives(1, false)" />
      <UInput variant="none" v-model.trim="filters.deleted_by" class="field-shell" :ui="{ base: 'input' }" placeholder="删除者" @keyup.enter="loadArchives(1, false)" />
      <UInput variant="none" v-model="filters.start_at" class="field-shell" :ui="{ base: 'input' }" type="datetime-local" />
      <UInput variant="none" v-model="filters.end_at" class="field-shell" :ui="{ base: 'input' }" type="datetime-local" />
      <UButton variant="outline" color="neutral" class="btn" type="button" :disabled="loading" @click="loadArchives(1, false)">筛选</UButton>
      <UButton variant="outline" color="neutral" class="btn" type="button" :disabled="loading" @click="resetFilters">重置</UButton>
    </div>

    <p class="meta">共 {{ meta.count }} 条归档记录</p>

    <div v-if="loading && !archives.length" class="loading-box">
      <SkeletonBlock :lines="4" :line-height="20" label="正在加载删除内容归档" />
    </div>
    <template v-else>
      <article
        v-for="item in archives"
        :key="item.id"
        class="archive-card"
        :class="{ 'archive-card--focused': Number(item.id) === Number(focusedArchiveId) }"
      >
        <div class="archive-head">
          <div class="archive-title">
            <strong>{{ item.title || fallbackTitle(item) }}</strong>
            <div class="archive-tags">
              <span class="badge">{{ formatTargetType(item.target_type) }}</span>
              <span class="badge badge--muted">{{ formatDeleteAction(item.delete_action) }}</span>
            </div>
          </div>
          <div class="archive-meta">
            <span>#{{ item.target_id || "-" }}</span>
            <span>{{ formatDateTime(item.created_at) }}</span>
            <UButton variant="outline" color="neutral" size="sm"
              v-if="canRestoreArchive(item)"
              class="btn btn-mini"
              type="button"
              :disabled="restoringId === item.id"
              @click="restoreArchive(item)"
            >
              {{ restoringId === item.id ? "恢复中..." : "恢复" }}
            </UButton>
          </div>
        </div>

        <p v-if="item.summary" class="archive-summary">{{ item.summary }}</p>
        <p class="meta">
          原作者：{{ item.original_author?.username || item.original_author_name || "-" }} ·
          删除者：{{ item.deleted_by?.username || item.deleted_by_name || "-" }}
        </p>

        <details class="archive-details">
          <summary>查看快照</summary>
          <pre v-if="item.content_md" class="archive-content">{{ item.content_md }}</pre>
          <pre class="archive-json">{{ formatSnapshot(item.snapshot) }}</pre>
        </details>
      </article>

      <UButton variant="outline" color="neutral" v-if="meta.hasMore" class="btn" type="button" :disabled="loading" @click="loadMoreArchives">
        {{ loading ? "加载中..." : "加载更多" }}
      </UButton>
      <p v-if="!archives.length" class="meta">当前没有匹配的删除归档。</p>
    </template>
  </section>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";

import SkeletonBlock from "../SkeletonBlock.vue";
import api from "../../services/api";
import { useUiStore } from "../../stores/ui";

const ui = useUiStore();
const route = useRoute();

const loading = ref(false);
const restoringId = ref(null);

const typeOptions = [
  { value: "", label: "全部" },
  { value: "TrickEntry", label: "Trick" },
  { value: "CompetitionNotice", label: "赛事公告" },
  { value: "CompetitionScheduleEntry", label: "锦标赛" },
  { value: "CompetitionPracticeLink", label: "补题链接" },
  { value: "Announcement", label: "站内公告" },
  { value: "IssueTicket", label: "工单" },
  { value: "Moment", label: "动态" },
  { value: "MomentComment", label: "动态评论" },
];

const archives = ref([]);
const focusedArchiveId = ref("");
const meta = reactive({
  count: 0,
  page: 1,
  hasMore: false,
});

const filters = reactive({
  target_type: "",
  delete_action: "",
  search: "",
  original_author: "",
  deleted_by: "",
  start_at: "",
  end_at: "",
});

function getErrorText(error, fallback = "操作失败") {
  const payload = error?.response?.data;
  if (!payload) return error?.message || fallback;
  if (typeof payload === "string") return payload;
  if (typeof payload.detail === "string") return payload.detail;
  return fallback;
}

function unpackListPayload(data) {
  if (Array.isArray(data)) {
    return { results: data, count: data.length };
  }
  const results = Array.isArray(data?.results) ? data.results : [];
  const count = Number.isFinite(data?.count) ? data.count : results.length;
  return { results, count };
}

function appendUniqueById(baseList, extraList) {
  const existed = new Set(baseList.map((item) => item.id));
  const merged = [...baseList];
  for (const item of extraList) {
    if (!existed.has(item.id)) {
      existed.add(item.id);
      merged.push(item);
    }
  }
  return merged;
}

function buildParams(page = 1) {
  const params = { page };
  if (focusedArchiveId.value) params.archive = focusedArchiveId.value;
  if (filters.target_type) params.target_type = filters.target_type;
  if (filters.delete_action) params.delete_action = filters.delete_action;
  if (filters.search.trim()) params.search = filters.search.trim();
  if (filters.original_author.trim()) params.original_author = filters.original_author.trim();
  if (filters.deleted_by.trim()) params.deleted_by = filters.deleted_by.trim();
  if (filters.start_at) params.start_at = filters.start_at;
  if (filters.end_at) params.end_at = filters.end_at;
  return params;
}

async function loadArchives(page = 1, append = false) {
  loading.value = true;
  try {
    const { data } = await api.get("/deleted-content-archives/", {
      params: buildParams(page),
    });
    const { results, count } = unpackListPayload(data);
    archives.value = append ? appendUniqueById(archives.value, results) : results;
    meta.count = count;
    meta.page = page;
    meta.hasMore = archives.value.length < count;
  } catch (error) {
    ui.error(getErrorText(error, "删除归档加载失败"));
  } finally {
    loading.value = false;
  }
}

async function reloadLoadedArchives() {
  const maxPage = Math.max(1, meta.page || 1);
  loading.value = true;
  try {
    let combined = [];
    let latestCount = 0;
    let reachedPage = 1;
    for (let pageIndex = 1; pageIndex <= maxPage; pageIndex += 1) {
      const { data } = await api.get("/deleted-content-archives/", {
        params: buildParams(pageIndex),
      });
      const { results, count } = unpackListPayload(data);
      combined = appendUniqueById(combined, results);
      latestCount = count;
      reachedPage = pageIndex;
      if (combined.length >= count || results.length === 0) break;
    }
    archives.value = combined;
    meta.count = latestCount;
    meta.page = reachedPage;
    meta.hasMore = combined.length < latestCount;
  } catch (error) {
    ui.error(getErrorText(error, "删除归档刷新失败"));
  } finally {
    loading.value = false;
  }
}

async function loadMoreArchives() {
  if (!meta.hasMore || loading.value) return;
  await loadArchives(meta.page + 1, true);
}

function setTargetType(value) {
  filters.target_type = value;
  loadArchives(1, false);
}

function resetFilters() {
  focusedArchiveId.value = "";
  filters.target_type = "";
  filters.delete_action = "";
  filters.search = "";
  filters.original_author = "";
  filters.deleted_by = "";
  filters.start_at = "";
  filters.end_at = "";
  loadArchives(1, false);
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

function formatDeleteAction(value) {
  return value === "hide" ? "隐藏" : value === "delete" ? "删除" : value || "-";
}

function formatTargetType(value) {
  return typeOptions.find((item) => item.value === value)?.label || value || "未知类型";
}

function fallbackTitle(item) {
  return `${formatTargetType(item.target_type)} #${item.target_id || "-"}`;
}

function formatSnapshot(snapshot) {
  try {
    return JSON.stringify(snapshot || {}, null, 2);
  } catch {
    return "{}";
  }
}

function canRestoreArchive(item) {
  return Boolean(
    item?.target_id &&
      (item.target_type === "Moment" || item.target_type === "MomentComment")
  );
}

async function restoreArchive(item) {
  if (!canRestoreArchive(item) || restoringId.value === item.id) return;
  const endpoint =
    item.target_type === "Moment"
      ? `/moments/${item.target_id}/restore/`
      : `/moment-comments/${item.target_id}/restore/`;
  restoringId.value = item.id;
  try {
    await api.post(endpoint, {});
    ui.success(item.target_type === "Moment" ? "动态已恢复到待审核" : "动态评论已恢复到待审核");
    await reloadLoadedArchives();
  } catch (error) {
    ui.error(getErrorText(error, "恢复失败"));
  } finally {
    restoringId.value = null;
  }
}

function syncFocusedArchiveFromRoute() {
  const value = String(route.query.archive || "").trim();
  focusedArchiveId.value = /^\d+$/.test(value) ? value : "";
}

onMounted(() => {
  syncFocusedArchiveFromRoute();
  loadArchives();
});

watch(
  () => route.query.archive,
  () => {
    syncFocusedArchiveFromRoute();
    loadArchives(1, false);
  },
);
</script>

<style scoped>
.manager-stack {
  display: grid;
  gap: 12px;
}

.section-head,
.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.section-head {
  justify-content: space-between;
  align-items: start;
}

.toolbar--chips {
  align-items: stretch;
}

.grow {
  flex: 1 1 320px;
}

.archive-card {
  display: grid;
  gap: 10px;
  padding: 14px;
  border-radius: var(--radius-xl);
  background: var(--ui-bg-muted);
  border: 1px solid var(--ui-border);
}

.archive-card--focused {
  border-color: color-mix(in srgb, var(--ui-primary) 45%, var(--ui-border));
  background: color-mix(in srgb, var(--ui-primary) 8%, var(--ui-bg-muted));
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--ui-primary) 10%, transparent);
}

.archive-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: start;
}

.archive-title {
  min-width: 0;
  display: grid;
  gap: 6px;
}

.archive-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.archive-meta {
  display: grid;
  gap: 4px;
  justify-items: end;
  color: var(--ui-text-muted);
  font-size: 13px;
  white-space: nowrap;
}

.badge {
  display: inline-flex;
  align-items: center;
  padding: 4px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  background: color-mix(in srgb, var(--ui-primary) 12%, var(--ui-bg));
  color: var(--ui-text-highlighted);
}

.badge--muted {
  background: var(--ui-bg);
  color: var(--ui-text-muted);
}

.archive-summary,
.meta {
  margin: 0;
}

.archive-summary {
  color: var(--ui-text-muted);
  white-space: pre-wrap;
  word-break: break-word;
}

.meta {
  color: var(--ui-text-muted);
}

.archive-details {
  display: grid;
  gap: 8px;
}

.archive-details summary {
  cursor: pointer;
  color: var(--ui-primary);
  font-weight: 600;
}

.archive-content,
.archive-json {
  margin: 0;
  padding: 12px;
  border-radius: var(--radius-lg);
  background: var(--ui-bg);
  border: 1px solid var(--ui-border);
  white-space: pre-wrap;
  word-break: break-word;
  overflow-x: auto;
  font-size: 13px;
  line-height: 1.6;
}

@media (max-width: 720px) {
  .archive-head {
    grid-template-columns: 1fr;
    display: grid;
  }

  .archive-meta {
    justify-items: start;
    white-space: normal;
  }
}
</style>
