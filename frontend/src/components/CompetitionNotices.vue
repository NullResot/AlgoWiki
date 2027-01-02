<template>
  <section class="notices">
    <nav v-if="detailMode" class="tools" aria-label="公告操作">
      <RouterLink :to="address()">‹ 全部赛事公告</RouterLink>
      <CopyPublicLink v-if="selected && sharePath" :path="sharePath" label="复制链接，赛事公告" />
    </nav>
    <template v-else>
      <search aria-label="筛选赛事公告">
        <input v-model="filters.query" class="input" type="search" maxlength="90" aria-label="搜索赛事公告"
          placeholder="搜公告标题或赛站，如 南昌" />
        <select class="select" v-model="filters.series" aria-label="赛事体系">
          <option value="">全部赛事</option>
          <option v-for="(label, key) in seriesLabels" :key="key" :value="key">{{ label }}</option>
        </select>
        <select class="select" v-model="filters.year" aria-label="公告年份">
          <option value="">全部年份</option>
          <option v-for="year in years" :key="year" :value="year">{{ year }} 年</option>
        </select>
        <select class="select" v-model="filters.stage" aria-label="赛事阶段">
          <option value="">全部阶段</option>
          <option v-for="key in stages" :key="key" :value="key">{{ stageLabels[key] || key }}</option>
        </select>
      </search>
      <div class="tools">
        <strong role="status">{{ loading ? "正在查找公告…" : error ? "加载未完成" : "共 " + visible.length + " 条公告" }}</strong>
        <div class="links">
          <button v-if="hasFilters" type="button" class="plain" @click="resetFilters">清空条件</button>
          <button type="button" class="plain" :disabled="loading || saving" @click="load">刷新</button>
          <button v-if="auth.isAuthenticated && !draft" class="btn btn-accent" type="button" @click="edit()">
            {{ manager ? "发布公告" : "投稿公告" }}
          </button>
        </div>
      </div>
    </template>

    <form v-if="draft && auth.isAuthenticated" ref="editor" class="notice-editor" @submit.prevent="submit">
      <header class="tools">
        <h2>{{ draft.id ? "修改赛事公告" : manager ? "发布赛事公告" : "投稿赛事公告" }}</h2>
        <button class="plain" type="button" :disabled="saving" @click="closeEditor">取消</button>
      </header>
      <fieldset :disabled="saving">
        <label class="full">公告标题
          <input class="input" v-model.trim="draft.title" required maxlength="220" placeholder="例如 2026 ICPC 南京站邀请函" />
        </label>
        <label>赛事体系
          <select v-model="draft.series" class="select" @change="draft.stage = editorStages(draft.series)[0]">
            <option v-for="(label, key) in seriesLabels" :key="key" :value="key">{{ label }}</option>
          </select>
        </label>
        <label>年份
          <input v-model.number="draft.year" type="number" class="input" min="2000" max="2099" required />
        </label>
        <label>赛事阶段
          <select v-model="draft.stage" class="select">
            <option v-for="key in editorStages(draft.series, draft.stage)" :key="key" :value="key">{{ stageLabels[key] || key }}</option>
          </select>
        </label>
        <div class="tools full">
          <label for="notice-body">公告正文</label>
          <div class="links">
            <button v-if="!draft.content_md" type="button" class="plain" @click="draft.content_md = NOTICE_CONTENT_TEMPLATE">插入模板</button>
            <RouterLink to="/extra/about?doc=announcement-guide" target="_blank" rel="noopener noreferrer">填写规范 ↗</RouterLink>
          </div>
        </div>
        <textarea id="notice-body" class="textarea full" rows="12" required v-model="draft.content_md"
          placeholder="支持 Markdown。请写明比赛时间、地点、报名条件和主办方公告来源。"></textarea>
        <label class="switch full" v-if="manager">
          <input v-model="draft.is_visible" type="checkbox" />对外显示
        </label>
      </fieldset>
      <p v-if="saveError" class="feedback" role="alert">{{ saveError }}</p>
      <div class="links">
        <button type="submit" class="btn btn-accent" :disabled="saving || !dirty">
          {{ saving ? "提交中…" : manager ? draft.id ? "保存修改" : "发布公告" : "提交审核" }}
        </button>
        <span v-if="!manager" class="meta">审核通过后才会更新公开内容。</span>
      </div>
    </form>

    <SkeletonBlock v-if="loading && (detailMode || !rows.length)" :lines="5" :line-height="22" label="正在读取公告" />
    <EmptyErrorState v-else-if="error" :title="detailMode ? '暂时无法打开这份公告' : '公告加载未完成'"
      :description="error" action-label="重新加载" tone="error" @action="load" />
    <article v-else-if="detailMode && selected" class="notice-detail-inline">
      <h1 ref="title" tabindex="-1">{{ selected.title }}</h1>
      <div class="details">
        <strong>{{ noticeSummary(selected) }}</strong>
        <span>发布于 {{ calendarInstant(selected.published_at || selected.created_at) }}</span>
        <span v-if="!sharePath">尚未公开</span>
      </div>
      <div v-if="!draft && auth.isAuthenticated" class="links manage">
        <button v-if="selected.can_edit" type="button" class="plain" @click="edit(selected)">修改公告</button>
        <button v-if="manager" class="plain remove" type="button" :disabled="saving" @click="remove">
          {{ saving ? "处理中…" : "删除公告" }}
        </button>
      </div>
      <RichText :text="publicBody(selected)" />
      <ContributorsPanel :contributors="selected.contributors || []" title="本条公告贡献者" />
    </article>
    <template v-else-if="!detailMode">
      <EmptyErrorState v-if="!visible.length" :title="hasFilters ? '没有匹配的公告' : '暂时没有赛事公告'"
        :description="hasFilters ? '可以只输入城市名，或清空年份和阶段。' : '公告公开后会显示在这里。'"
        :action-label="hasFilters ? '清空条件' : '刷新列表'" @action="hasFilters ? resetFilters() : load()" />
      <ol v-else class="notice-list" aria-label="赛事公告列表" :aria-busy="loading">
        <li v-for="row in visible" :key="row.id" class="notice-row">
          <RouterLink :to="address(row.id)" class="notice-main-btn" :id="'notice-link-' + row.id">
            <span class="badge">{{ seriesLabels[row.series] || row.series }}</span>
            <strong>{{ row.title }}</strong>
            <span class="meta">
              {{ row.year }} · {{ stageLabels[row.stage] || row.stage }} · {{ calendarInstant(row.published_at || row.created_at).slice(0, 10) }} 发布
              <span v-if="!row.is_visible || row.status !== 'approved'"> · 尚未公开</span>
            </span>
            <span class="arrow" aria-hidden="true">›</span>
          </RouterLink>
        </li>
      </ol>
      <ContributorsPanel v-if="credits.length" :contributors="credits" title="本页录入者" creator-badge-text="录入者" />
    </template>
  </section>
</template>

<script setup>
import { computed, defineAsyncComponent, nextTick, reactive, ref, watch } from "vue";
import { onBeforeRouteUpdate, RouterLink, useRoute, useRouter } from "vue-router";

import ContributorsPanel from "./ContributorsPanel.vue";
import CopyPublicLink from "./CopyPublicLink.vue";
import EmptyErrorState from "./EmptyErrorState.vue";
import SkeletonBlock from "./SkeletonBlock.vue";
import { useRequestControllers } from "../composables/useRequestControllers";
import { useUnsavedGuard } from "../composables/useUnsavedGuard";
import api, { isRequestCanceled } from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { calendarInstant } from "../utils/contestCalendar";
import { aggregateCreatorContributors } from "../utils/contributors";
import { extractApiError } from "../utils/format";
import { safeScrollIntoView, safeScrollTo } from "../utils/motion";
import { editorStages, filterNotices, noticeId, noticeSummary, seriesLabels, stageLabels, NOTICE_CONTENT_TEMPLATE } from "../utils/noticeCatalog";
import { contestPath, publicBody } from "../utils/publicLinks";

const RichText = defineAsyncComponent(() => import("./RichText.vue"));
const props = defineProps({ tab: { type: String, required: true }, readIndex: { type: Function, required: true } });
const emit = defineEmits(["changed"]);
const auth = useAuthStore();
const ui = useUiStore();
const route = useRoute();
const router = useRouter();
const requests = useRequestControllers();
const manager = computed(() => auth.isSchoolOrHigher);
const rows = ref([]);
const selected = ref(null);
const title = ref(null);
const loading = ref(false);
const error = ref("");
const detailMode = computed(() => route.query.notice !== undefined);
const sharePath = computed(() => contestPath("notice", selected.value));
const filters = reactive({ query: "", series: "", year: "", stage: "" });
const hasFilters = computed(() => Object.values(filters).some(Boolean));
const visible = computed(() => filterNotices(rows.value, filters));
const years = computed(() => [...new Set(rows.value.map(row => row.year).filter(Boolean))].sort((a, b) => b - a));
const stages = computed(() => [...new Set(rows.value.map(row => row.stage).filter(Boolean))]);
const credits = computed(() => aggregateCreatorContributors(rows.value, {
  userKey: "created_by", getTime: item => item.published_at || item.created_at,
}));

function address(id) {
  const query = { tab: props.tab };
  if (id) query.notice = id;
  return { name: "competitions", query };
}

function resetFilters() {
  Object.assign(filters, { query: "", series: "", stage: "", year: "" });
}

async function load() {
  const request = requests.replace("content");
  loading.value = true;
  error.value = "";
  const wasReading = selected.value?.id;
  const detail = detailMode.value;
  selected.value = null;
  try {
    if (detail) {
      const id = noticeId(route.query.notice);
      if (!id) {
        error.value = "链接中的公告编号无效。请返回全部公告，按赛站或标题查找。";
        return;
      }
      const { data } = await api.get("/competition-notices/" + id + "/", {
        params: manager.value ? { include_hidden: 1 } : {}, signal: request.signal,
      });
      if (!requests.isCurrent("content", request)) return;
      selected.value = data;
    } else {
      const items = await props.readIndex(request.signal);
      if (!requests.isCurrent("content", request)) return;
      rows.value = items;
    }
  } catch (err) {
    if (isRequestCanceled(err) || !requests.isCurrent("content", request)) return;
    error.value = detail && err.response?.status === 404
      ? "这份公告可能已下架或尚未公开。请返回全部公告核对。"
      : extractApiError(err, "请检查网络连接后再试。");
  } finally {
    if (requests.release("content", request)) loading.value = false;
  }
  await nextTick();
  if (route.name !== "competitions" || request.signal.aborted) return;
  if (selected.value) {
    document.title = selected.value.title + " · AlgoWiki";
    title.value?.focus({ preventScroll: true });
    safeScrollTo({ top: 0, behavior: "instant" });
  } else if (!detail) {
    document.title = "赛事公告 · AlgoWiki";
    if (wasReading) {
      const source = document.getElementById("notice-link-" + wasReading);
      source?.focus({ preventScroll: true });
      safeScrollIntoView(source, { block: "nearest", behavior: "instant" });
    }
  }
}

const editor = ref(null);
const draft = ref(null);
const original = ref(null);
const saving = ref(false);
const saveError = ref("");
const dirty = computed(() => draft.value && Object.keys(original.value).some(k => original.value[k] !== draft.value[k]));
const { confirmDiscard } = useUnsavedGuard(dirty, {
  title: "放弃尚未提交的公告？", message: "离开后，这次编辑的内容会丢失。", cancelText: "继续编辑",
});
onBeforeRouteUpdate((to, from) =>
  (to.query.tab === from.query.tab && to.query.notice === from.query.notice) || confirmDiscard()
);

watch(() => route.query.notice, () => {
  if (route.name !== "competitions") return;
  draft.value = null;
  load();
}, { immediate: true });

function edit(item) {
  original.value = {
    id: item?.id || null,
    title: item?.title || "",
    content_md: item?.content_md || "",
    year: item?.year || Number(filters.year) || new Date().getFullYear(),
    series: item?.series || filters.series || "icpc",
    stage: item?.stage || (filters.series && editorStages(filters.series).includes(filters.stage)
      ? filters.stage : editorStages(filters.series || "icpc")[0]),
    is_visible: item?.is_visible ?? true,
  };
  draft.value = { ...original.value };
  saveError.value = "";
  nextTick(() => {
    editor.value?.querySelector("input")?.focus({ preventScroll: true });
    safeScrollIntoView(editor.value, { block: "start" });
  });
}

async function closeEditor() {
  if (!saving.value && await confirmDiscard({ confirmText: "放弃编辑" })) draft.value = null;
}

async function submit() {
  if (!draft.value || !dirty.value || saving.value) return;
  const { id, ...payload } = draft.value;
  if (!payload.title.trim() || !payload.content_md.trim() || payload.content_md.trim() === NOTICE_CONTENT_TEMPLATE.trim()) {
    saveError.value = "请填写公告标题和实际内容。使用模板时，请把示例改为真实的比赛信息。";
    return;
  }
  if (!manager.value) payload.is_visible = false;
  const request = requests.replace("save");
  saving.value = true;
  saveError.value = "";
  try {
    const { data } = id
      ? await api.patch("/competition-notices/" + id + "/", payload, { signal: request.signal })
      : await api.post("/competition-notices/", payload, { signal: request.signal });
    if (!requests.isCurrent("save", request)) return;
    draft.value = null;
    emit("changed");
    if (!manager.value || data.status === "pending") {
      ui.success("公告已提交审核。", "提交成功", 7500, {
        action: { label: "我的投稿", onClick: () => router.push("/profile/learning") },
      });
    } else {
      ui.success(id ? "公告已更新" : data.is_visible ? "公告已发布" : "公告已保存，暂未公开。");
      if (id) await load();
      else await router.push(address(data.id));
    }
  } catch (err) {
    if (!isRequestCanceled(err)) saveError.value = extractApiError(err, "赛事公告暂时无法提交，请重试。");
  } finally {
    if (requests.release("save", request)) saving.value = false;
  }
}

async function remove() {
  const item = selected.value;
  if (!item || !manager.value || saving.value) return;
  const confirmed = await ui.confirm({
    title: "删除赛事公告", message: "确认删除《" + item.title + "》吗？删除后原链接将失效。",
    confirmText: "确认删除", cancelText: "保留", tone: "danger",
  });
  if (!confirmed || selected.value?.id !== item.id) return;
  saving.value = true;
  try {
    await api.delete("/competition-notices/" + item.id + "/");
    emit("changed");
    ui.success("赛事公告已删除");
    await router.replace(address());
  } catch (err) {
    ui.error(extractApiError(err, "赛事公告删除失败"));
  } finally {
    saving.value = false;
  }
}
</script>

<style scoped>
.notices { display: grid; min-width: 0; margin: 0; gap: 16px; color: var(--text); }
.tools, .links, .details { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 14px; }
.tools { justify-content: space-between; }
.tools strong { font-size: 15px; }
.tools a, .links a, .plain {
  display: inline-flex; align-items: center; padding: 0; min-height: 38px;
  border: 0; background: transparent; cursor: pointer; color: var(--link); font-weight: 600; font-size: 14px;
}
.plain:disabled { color: var(--text-soft); cursor: wait; }
.plain:hover, .tools a:hover { text-decoration: underline; text-underline-offset: 4px; }
.remove { color: var(--danger); }
search { display: grid; grid-template-columns: minmax(220px, 2.6fr) repeat(3,minmax(112px,1fr)); gap: 10px; }
.input, .select { width: 100%; min-width: 0; min-height: 44px; }
.notice-list { margin: 0; padding: 0; list-style: none; display: grid; grid-template-columns: minmax(0, 1fr); }
.notice-row { border-top: 1px solid var(--hairline); }
.notice-main-btn {
  display: grid; grid-template-columns: 74px minmax(0,1fr) auto; align-items: center;
  padding: 18px 8px 18px 2px; gap: 5px 15px; color: var(--text-strong);
}
.notice-main-btn:hover { background: var(--surface-soft); }
.notice-main-btn:hover strong { color: var(--link); }
.notice-main-btn strong { font-size: 17px; line-height: 1.55; overflow-wrap: anywhere; }
.badge { font-weight: 650; font-size: 14px; color: var(--accent); }
.meta, .details { color: var(--text-soft); font-size: 14px; }
.notice-main-btn .meta { grid-column: 2; font-variant-numeric: tabular-nums; }
.arrow { grid-column: 3; grid-row: 1 / 3; color: var(--link); font-size: 24px; }
.notice-detail-inline {
  min-width: 0; width: min(100%, 880px); margin-inline: auto;
  display: grid; gap: 16px; grid-template-columns: minmax(0, 1fr); overflow-wrap: anywhere;
}
.notice-detail-inline h1 { font-size: clamp(23px, 3vw, 34px); line-height: 1.4; margin: 0; }
.details { padding-bottom: 16px; border-bottom: 1px solid var(--hairline); }
.details strong { color: var(--accent); }
.manage { margin-block: -6px; }
.notice-editor {
  display: grid; gap: 16px; min-width: 0; padding: 16px; background: var(--surface);
  border: 1px solid var(--hairline); border-radius: var(--radius-md); scroll-margin-top: 96px;
}
.notice-editor h2 { margin: 0; font-size: 20px; }
fieldset { display: grid; gap: 12px; grid-template-columns: repeat(3, minmax(0, 1fr)); border: 0; padding: 0; margin: 0; min-inline-size: 0; }
label { display: grid; gap: 6px; font-size: 14px; font-weight: 600; min-width: 0; }
.full { grid-column: 1 / -1; }
.textarea { font-size: 16px; min-width: 0; min-height: 16rem; line-height: 1.7; resize: vertical; }
.switch { display: flex; align-items: center; }
.feedback { margin: 0; border-left: 3px solid var(--danger); padding-left: 10px; }
@media (max-width: 780px) {
  .notices { gap: 10px; }
  search { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
  search input { grid-column: 1 / -1; font-size: 16px; }
  search .select { font-size: 14px; padding-inline: 8px; }
  .tools { gap: 4px 10px; }
  .links { gap: 8px; }
  .notice-main-btn { grid-template-columns: auto minmax(0,1fr) auto; gap: 6px 10px; padding: 14px 0; }
  .notice-main-btn .meta { grid-row: 1; font-size: 13px; }
  .notice-main-btn strong { grid-row: 2; grid-column: 1 / 3; font-size: 16px; }
  .notice-detail-inline { gap: 12px; }
  fieldset { grid-template-columns: repeat(2,minmax(0,1fr)); }
  fieldset > label:nth-child(2) { grid-column: 1 / -1; }
}
</style>
