<template>
  <section class="manager-stack">
    <header class="section-head">
      <div>
        <h2>邀请管理</h2>
        <p class="meta">查看邀请码来源、被邀请用户状态和贡献奖励。大量同校注册不拦截，异常账号由管理员手动回滚。</p>
      </div>
      <UButton variant="outline" color="neutral" class="btn" type="button" :disabled="loading" @click="loadRecords">
        {{ loading ? "刷新中..." : "刷新" }}
      </UButton>
    </header>

    <div class="toolbar">
      <UInput variant="none" v-model.trim="filters.search" class="field-shell" :ui="{ base: 'input grow' }" placeholder="搜索邀请人、被邀请人、学校或邀请码" @keyup.enter="loadRecords" />
      <FieldSelect v-model="filters.status" class="select"
        :items="[{ label: '全部状态', value: '' }, { label: '待生效', value: 'pending' }, { label: '已生效', value: 'effective' }, { label: '已回滚', value: 'rolled_back' }, { label: '已拒绝', value: 'rejected' }]" />
      <UButton variant="outline" color="neutral" class="btn" type="button" @click="loadRecords">筛选</UButton>
      <UButton variant="outline" color="neutral" class="btn" type="button" @click="resetFilters">重置</UButton>
    </div>

    <section class="invite-admin-grid">
      <article v-for="item in records" :key="item.id" class="invite-admin-card">
        <div class="invite-admin-main">
          <div class="invite-admin-head">
            <span class="status-pill" :class="`status-pill--${item.status}`">{{ statusLabel(item.status) }}</span>
            <p class="meta">
              邀请码 {{ item.code_snapshot || "-" }} · 奖励 {{ item.reward_delta || 0 }} · 创建 {{ formatDateTime(item.created_at) }}
            </p>
          </div>
          <div class="invite-pair">
            <template v-for="(member, memberIndex) in pairMembers(item)" :key="member.key">
              <span v-if="memberIndex > 0" class="pair-arrow" aria-hidden="true">→</span>
              <div class="user-mini-card">
                <img
                  class="user-mini-avatar"
                  :src="member.user?.avatar_url || DEFAULT_AVATAR_URL"
                  :alt="`${member.user?.username || '用户'} 头像`"
                  width="36"
                  height="36"
                  loading="lazy"
                  @error="handleAvatarError"
                />
                <div class="user-mini-copy">
                  <span>{{ member.label }}</span>
                  <strong>{{ member.user?.username || "已注销用户" }}</strong>
                  <small>{{ member.user?.school_name || "未填写学校" }}</small>
                </div>
              </div>
            </template>
          </div>
          <p v-if="item.review_note" class="meta">备注：{{ item.review_note }}</p>
        </div>
        <div class="invite-actions">
          <UButton variant="outline" color="neutral" size="sm" class="btn btn-mini" type="button" :disabled="actingId === item.id || item.status !== 'pending'" @click="runAction(item, 'activate')">
            {{ actingId === item.id ? "处理中..." : "手动生效" }}
          </UButton>
          <UButton variant="outline" color="neutral" size="sm" class="btn btn-mini" type="button" :disabled="actingId === item.id || item.status === 'rolled_back'" @click="runAction(item, 'rollback')">
            回滚
          </UButton>
          <UButton color="error" size="sm" class="btn btn-mini btn-danger" type="button" :disabled="actingId === item.id || item.status === 'rejected'" @click="runAction(item, 'reject')">
            拒绝
          </UButton>
        </div>
      </article>
    </section>

    <UButton variant="outline" color="neutral" v-if="meta.next" class="btn" type="button" :disabled="loadingMore" @click="loadMore">
      {{ loadingMore ? "加载中..." : "加载更多" }}
    </UButton>
    <p v-if="!records.length && !loading" class="meta">当前没有匹配的邀请记录。</p>
  </section>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";

import api from "../../services/api";
import { useUiStore } from "../../stores/ui";

const ui = useUiStore();
const records = ref([]);
const loading = ref(false);
const loadingMore = ref(false);
const actingId = ref(null);
const DEFAULT_AVATAR_URL = "/wiki-assets/default-avatar.svg";

const filters = reactive({
  search: "",
  status: "",
});

const meta = reactive({
  count: 0,
  next: "",
  page: 1,
});

function pairMembers(item) {
  return [
    { key: "inviter", label: "邀请人", user: item?.inviter || null },
    { key: "invitee", label: "被邀请人", user: item?.invitee || null },
  ];
}

function handleAvatarError(event) {
  const image = event?.target;
  if (!image || image.dataset.fallbackApplied === "1") return;
  image.dataset.fallbackApplied = "1";
  image.src = DEFAULT_AVATAR_URL;
}

function unpackListPayload(data) {
  if (Array.isArray(data)) {
    return { results: data, count: data.length, next: "" };
  }
  return {
    results: Array.isArray(data?.results) ? data.results : [],
    count: Number(data?.count || 0),
    next: data?.next || "",
  };
}

function nextPageFromUrl(value) {
  try {
    const url = new URL(value, window.location.origin);
    return Number(url.searchParams.get("page") || 1);
  } catch {
    return meta.page + 1;
  }
}

function statusLabel(value) {
  const labels = {
    pending: "待生效",
    effective: "已生效",
    rolled_back: "已回滚",
    rejected: "已拒绝",
  };
  return labels[value] || value || "未知";
}

function formatDateTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("zh-CN", { hour12: false });
}

async function loadRecords(page = 1, append = false) {
  loading.value = !append;
  loadingMore.value = append;
  try {
    const params = { page };
    if (filters.search) params.search = filters.search;
    if (filters.status) params.status = filters.status;
    const { data } = await api.get("/invitations/", { params });
    const parsed = unpackListPayload(data);
    records.value = append ? [...records.value, ...parsed.results] : parsed.results;
    meta.count = parsed.count;
    meta.next = parsed.next;
    meta.page = page;
  } catch (error) {
    ui.error(error?.response?.data?.detail || "邀请记录加载失败");
  } finally {
    loading.value = false;
    loadingMore.value = false;
  }
}

function resetFilters() {
  filters.search = "";
  filters.status = "";
  loadRecords();
}

function loadMore() {
  if (!meta.next) return;
  loadRecords(nextPageFromUrl(meta.next), true);
}

async function reloadLoadedPages() {
  const maxPage = Math.max(1, meta.page || 1);
  loading.value = true;
  try {
    let combined = [];
    let latestCount = 0;
    let latestNext = "";
    let reachedPage = 1;
    for (let pageIndex = 1; pageIndex <= maxPage; pageIndex += 1) {
      const params = { page: pageIndex };
      if (filters.search) params.search = filters.search;
      if (filters.status) params.status = filters.status;
      const { data } = await api.get("/invitations/", { params });
      const parsed = unpackListPayload(data);
      combined = [...combined, ...parsed.results];
      latestCount = parsed.count;
      latestNext = parsed.next;
      reachedPage = pageIndex;
      if (!parsed.next) break;
    }
    records.value = combined;
    meta.count = latestCount;
    meta.next = latestNext;
    meta.page = reachedPage;
  } catch (error) {
    ui.error(error?.response?.data?.detail || "邀请记录加载失败");
  } finally {
    loading.value = false;
  }
}

async function runAction(item, action) {
  const confirmMap = {
    activate: {
      title: "确认手动生效邀请奖励",
      message: "确认手动生效这条邀请记录？被邀请用户需已完成手机号验证。",
      confirmText: "确认生效",
      danger: false,
    },
    rollback: {
      title: "确认回滚邀请贡献",
      message: "回滚后将扣回该邀请产生的贡献积分奖励。",
      confirmText: "确认回滚",
      danger: true,
    },
    reject: {
      title: "确认拒绝邀请记录",
      message: "拒绝后该邀请关系将标记为无效且不再发放奖励。",
      confirmText: "确认拒绝",
      danger: true,
    },
  };
  const cfg = confirmMap[action] || { title: "确认执行操作", message: "", confirmText: "确认", danger: false };
  const confirmed = await ui.confirm({
    ...cfg,
    cancelText: "取消",
  });
  if (!confirmed) return;
  actingId.value = item.id;
  try {
    await api.post(`/invitations/${item.id}/${action}/`, { review_note: `admin ${action}` });
    await reloadLoadedPages();
    ui.success("邀请记录已更新");
  } catch (error) {
    ui.error(error?.response?.data?.detail || "操作失败");
  } finally {
    actingId.value = null;
  }
}

onMounted(loadRecords);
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

.section-head h2,
.meta {
  margin: 0;
}

.section-head .meta {
  margin-top: 4px;
}

.meta {
  color: var(--ui-text-muted);
  font-size: 13px;
}

.grow {
  flex: 1 1 260px;
  min-width: 0;
}

.toolbar .select {
  width: auto;
  min-width: 128px;
}

.invite-admin-grid {
  display: grid;
  gap: 10px;
}

.invite-admin-card {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 14px;
  align-items: center;
  padding: 12px 14px;
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-xl);
  background: var(--ui-bg-muted);
}

.invite-admin-main {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.invite-admin-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
}

.invite-pair {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  gap: 10px;
  align-items: center;
}

.pair-arrow {
  color: var(--ui-text-muted);
  font-weight: 800;
}

.user-mini-card {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-lg);
  background: var(--ui-bg);
}

.user-mini-avatar {
  width: 36px;
  height: 36px;
  flex: 0 0 36px;
  border-radius: 50%;
  object-fit: cover;
  display: block;
}

.user-mini-copy {
  min-width: 0;
  display: grid;
  gap: 1px;
}

.user-mini-copy span,
.user-mini-copy small {
  color: var(--ui-text-muted);
  font-size: 12px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-mini-copy strong {
  font-size: 14px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.invite-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
}

.btn-mini {
  min-height: 28px;
  padding: 4px 10px;
  font-size: 13px;
}

.btn.danger {
  color: #b91c1c;
  border-color: color-mix(in srgb, #dc2626 30%, var(--ui-border));
}

.status-pill {
  width: fit-content;
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  padding: 3px 9px;
  color: var(--ui-text-muted);
  font-size: 12px;
  font-weight: 800;
  line-height: 1.3;
}

.status-pill--effective {
  border-color: color-mix(in srgb, var(--ui-success) 38%, var(--ui-border));
  color: var(--ui-success);
  background: color-mix(in srgb, var(--ui-success) 10%, transparent);
}

.status-pill--rolled_back,
.status-pill--rejected {
  border-color: color-mix(in srgb, var(--ui-error) 38%, var(--ui-border));
  color: var(--ui-error);
  background: color-mix(in srgb, var(--ui-error) 10%, transparent);
}

@media (max-width: 760px) {
  .invite-admin-card {
    grid-template-columns: 1fr;
  }

  .invite-pair {
    grid-template-columns: 1fr;
  }

  .pair-arrow {
    display: none;
  }

  .invite-actions {
    justify-content: flex-start;
  }
}
</style>
