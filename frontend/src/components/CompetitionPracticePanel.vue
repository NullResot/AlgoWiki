<template>
  <section class="practice-page">
    <LocalImportPicker v-if="importOptions.length" noun="赛事" unit="场" :options="importOptions"
      :busy="loadingProgress || Boolean(saving)" @import="importGuestProgress" @remove="removeLocal" />
    <details v-else-if="localItems.length" class="local-records">
      <summary>管理本机收藏（{{ localItems.length }} 场）</summary>
      <p>只移除这台设备的收藏，不影响账号。若场次下架，也可以在此移除。</p>
      <div v-for="item in localItems" :key="bookmarkKey(item)">
        <span>{{ item.year }} {{ item.short_name }}</span>
        <button type="button" class="text-btn" :disabled="Boolean(saving)" @click="removeLocal(item)">移除本机收藏</button>
      </div>
    </details>
    <div v-if="focusedPracticeId" class="practice-actions">
      <RouterLink class="back-link" :to="{ name: 'competitions', query: { tab: route.query.tab } }">‹ 全部往届赛事</RouterLink>
      <CopyPublicLink v-if="!loadingRows && rows.length === 1" :path="contestPath('practice', rows[0])" label="复制链接，赛事资料" />
    </div>
    <section v-else class="practice-toolbar" aria-label="查找赛事资料">
      <nav class="queues" aria-label="按收藏筛选赛事">
        <button
          v-for="tab in tabs" :key="tab.key" type="button" :aria-pressed="filters.progress === tab.key"
          @click="apply({ progress: tab.key })"
        >{{ tab.name }} <span v-if="tab.count != null">{{ tab.count }}</span></button>
      </nav>
      <form role="search" class="practice-search" @submit.prevent="apply({ search: keyword.trim() })">
        <div class="keyword">
          <input
            v-model="keyword" class="input" type="search" placeholder="搜赛站或学校，如 2025 沈阳站"
            aria-label="搜索赛事资料" maxlength="120" @search="submitClearedSearch"
          />
          <button type="submit" class="btn btn-accent">搜索</button>
        </div>
        <div class="filter-selects">
          <select class="select" aria-label="年份" :value="filters.year" @change="apply({ year: $event.target.value })">
            <option value="all">全部年份</option>
            <option v-for="year in taxonomy.years" :key="year" :value="String(year)">{{ year }}</option>
          </select>
          <select class="select" aria-label="赛事体系" :value="filters.series" @change="apply({ series: $event.target.value })">
            <option v-for="item in seriesOptions" :key="item.key" :value="item.key">{{ item.name }}</option>
          </select>
          <select class="select" aria-label="赛事类型" :value="filters.stage" @change="apply({ stage: $event.target.value })">
            <option v-for="item in stageOptions" :key="item.key" :value="item.key">{{ item.name }}</option>
          </select>
          <select class="select" aria-label="资料来源" :value="filters.has_links ? 'links' : filters.reference"
            @change="apply({ reference: $event.target.value, has_links: false })">
            <option v-for="item in referenceOptions" :key="item.key" :value="item.key">{{ item.name }}</option>
          </select>
        </div>
        <button v-if="filterActive" class="text-btn" type="button" @click="resetFilters">重置筛选</button>
      </form>
    </section>

    <div class="practice-actions">
      <div class="results-summary" role="status">
        <strong>{{ loadingRows ? "查找中…" : rowsError ? "加载失败" : "找到 " + total + " 条资料" }}</strong>
        <span v-if="progressError">{{ progressError }} <button class="text-btn" type="button" @click="refreshProgress">重试</button></span>
        <span v-else>{{ auth.isAuthenticated ? "收藏仅自己可见，可跨设备查看" : "收藏保存在本机，登录后可导入" }}</span>
        <button
          v-if="foldedCount && !loadingRows && !rowsError" class="text-btn show-copies" type="button"
          :aria-expanded="showCopies" aria-controls="practice-results" @click="showCopies = !showCopies"
        >{{ showCopies ? "收起同场资料" : "展开同场资料（" + foldedCount + "）" }}</button>
        <RouterLink v-if="localItems.length && !auth.isAuthenticated" class="text-btn" to="/bookmarks">查看本机收藏</RouterLink>
      </div>
      <div class="editor-actions">
        <button type="button" class="text-btn" :disabled="loadingRows" @click="reload">刷新</button>
        <template v-if="auth.isAuthenticated">
          <button v-if="proposalEditor?.dirty && !proposalEditor?.visible" type="button" class="text-btn"
            @click="proposalEditor.resume()">继续填写</button>
          <button v-if="!proposalEditor?.isEditing(null) || (!proposalEditor.visible && !proposalEditor.dirty)"
            type="button" class="text-btn" :disabled="proposalEditor?.saving" @click="proposalEditor.open()">提交新场次</button>
          <RouterLink class="text-btn" to="/profile/learning">我的投稿</RouterLink>
          <RouterLink v-if="auth.isManager" class="text-btn" :to="{ name: 'review-practice' }">审核赛事资料</RouterLink>
        </template>
      </div>
    </div>
    <ContestProposalEditor v-if="auth.isAuthenticated" :key="auth.user?.id" ref="proposalEditor" :defaults="proposalDefaults" />
    <section ref="resultArea" id="practice-results" class="practice-results" aria-label="赛事资料" :aria-busy="loadingRows">
      <SkeletonBlock v-if="loadingRows" :lines="5" :line-height="35" label="正在查找赛事资料" />
      <EmptyErrorState
        v-else-if="rowsError" tone="error" title="赛事资料暂时无法加载" :description="rowsError"
        action-label="重新加载" @action="loadRows"
      />
      <EmptyErrorState
        v-else-if="!rows.length"
        :title="focusedPracticeId ? '这场比赛可能已移除' : filters.progress !== 'all' ? '这里还没有符合条件的比赛' : '没有匹配的比赛'"
        :description="filters.progress !== 'all' ? '在全部赛事中点「收藏」，以后可从这里找到这份资料。' : '试试更短的赛站名，或清空筛选条件。'"
        action-label="查看全部场次" @action="resetFilters"
      />
      <template v-else>
        <div class="row-head" aria-hidden="true">
          <span>年份 / 赛事</span><span>赛站与场次</span><span>外部资料 ↗</span><span>收藏资料</span>
        </div>
        <article
          v-for="row in visibleRows" :key="row.id" class="round"
          :data-practice-id="focusedPracticeId || undefined"
          :data-practice-title="focusedPracticeId ? row.year + ' ' + row.displayName : undefined"
        >
          <div class="round-info">
            <strong>{{ row.year }}</strong>
            <span>{{ labelOf(seriesOptions, row.series) }} · {{ labelOf(stageOptions, row.stage) }}</span>
          </div>
          <details class="round-detail" :open="Boolean(focusedPracticeId)">
            <summary>
              <strong>{{ row.displayName }}</strong>
              <span v-if="row.fullTitle && row.fullTitle !== row.displayName" class="round-label">{{ row.fullTitle }}</span>
              <span v-if="row.reference?.explanation" class="source-copy"
                :class="{ 'source-copy--review': row.reference.kind === 'review' }">
                {{ row.reference.explanation }}
              </span>
            </summary>
            <div class="round-extra">
              <p v-if="row.event_date_text || row.event_date">原记录日期 {{ row.event_date_text || formatDate(row.event_date) }}</p>
              <p v-if="row.organizer && !row.teamLink">承办或备注 {{ row.organizer }}</p>
              <p v-if="row.practice_links_note && row.practice_links_note !== '待补充' && row.practice_links_note !== row.event_date_text">原始备注 {{ row.practice_links_note }}</p>
              <p v-if="row.titleNote">原赛名附注 {{ row.titleNote }}</p>
              <p v-if="row.reference?.checked_on">资料核对日期 {{ row.reference.checked_on }}</p>
              <p v-if="row.supplement">
                根据 <a :href="row.supplement" target="_blank" rel="noopener noreferrer">题库目录 ↗</a> 补充入口，访问条件以题库为准。
              </p>
              <p v-if="formatSource(row)">资料来源 {{ formatSource(row) }}</p>
              <div class="editor-actions">
                <a v-if="row.otherSource" :href="row.otherSource" target="_blank" rel="noopener noreferrer">原始链接 ↗</a>
                <RouterLink v-if="!focusedPracticeId" :to="{ name: 'competitions', query: { tab: route.query.tab, ...contestReference(row) } }">单场链接</RouterLink>
                <CopyPublicLink v-if="!focusedPracticeId" :path="contestPath('practice', row)" :label="'复制链接，' + row.displayName" />
                <button v-if="auth.isAuthenticated" type="button" class="text-btn" :disabled="proposalEditor?.saving" @click="proposalEditor.open(row)">提交修改</button>
                <button v-if="auth.isManager" type="button" class="text-btn remove" :disabled="removingRowId === row.id || proposalEditor?.saving" @click="removePracticeRow(row)">
                  {{ removingRowId === row.id ? "删除中…" : "删除" }}
                </button>
              </div>
            </div>
          </details>
          <div class="round-links">
            <strong v-if="row.reference?.kind === 'review'" class="review-note">资料待核对</strong>
            <a v-if="row.reference" class="source-link"
              :href="row.reference.url" target="_blank" rel="noopener noreferrer"
              :aria-label="row.reference.label + '，' + row.displayName + '（新标签页）'">
              {{ row.reference.label }} <span aria-hidden="true">↗</span>
            </a>
            <a v-if="row.report" class="source-link report-link"
              :href="row.report.url" target="_blank" rel="noopener noreferrer"
              :aria-label="row.report.label + '，' + row.displayName + '（新标签页）'">
              {{ row.report.label }} <span aria-hidden="true">↗</span>
            </a>
            <a
              v-for="(link, index) in row.safeLinks" :key="index" :href="link.url" target="_blank" rel="noopener noreferrer"
              :aria-label="row.displayName + '，前往 ' + link.label + '（新标签页）'"
            >{{ link.label }} <span aria-hidden="true">↗</span></a>
            <a
              v-if="row.teamLink" :href="row.teamLink" target="_blank" rel="noopener noreferrer"
              :aria-label="row.displayName + '，在 QOJ 加入团队（新标签页）'"
            >QOJ 加入团队 <span aria-hidden="true">↗</span></a>
            <span v-if="!row.reference && !row.safeLinks.length" class="no-links">
              {{ row.otherSource ? "展开赛名查看原始链接" : "暂缺外部资料" }}
            </span>
            <small v-if="row.displayNote && row.displayNote !== '待补充'">{{ row.displayNote }}</small>
          </div>
          <div class="bookmark-cell">
            <button
              class="bookmark-round" type="button" :aria-pressed="Boolean(statusFor(row))"
              :disabled="Boolean(saving) || loadingProgress || Boolean(progressError)"
              :aria-label="(saving === row.id ? '保存中' : statusFor(row) ? '已收藏，点击取消' : '收藏') + '，' + row.displayName"
              @click="toggleBookmark(row)"
            >
              <svg width="15" height="17" viewBox="0 0 16 18" :fill="statusFor(row) ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M3 1.5h10a1 1 0 0 1 1 1v14L8 13l-6 3.5v-14a1 1 0 0 1 1-1z"/></svg>
              {{ saving === row.id ? "保存中…" : statusFor(row) ? "已收藏" : "收藏" }}
            </button>
          </div>
        </article>
      </template>
    </section>
    <nav v-if="!focusedPracticeId && (filters.page > 1 || hasNext)" class="practice-pagination" aria-label="赛事资料翻页">
      <button type="button" class="btn" :disabled="loadingRows || filters.page <= 1" @click="turnPage(-1)">上一页</button>
      <span>第 {{ filters.page }} 页</span>
      <button type="button" class="btn" :disabled="loadingRows || !hasNext" @click="turnPage(1)">下一页</button>
    </nav>
    <div v-if="!loadingRows" class="practice-source">
      <p>外部资料由各平台提供，内容、题序和访问权限以原站为准。</p>
      <p>资料来自 <a :href="practiceSourceUrl" target="_blank" rel="noopener noreferrer">hh2048 / 历年 XCPC 赛事补题链接整理 ↗</a> 和社区补充。</p>
      <RouterLink v-if="!auth.isAuthenticated" :to="{ name: 'auth', query: { redirect: route.fullPath } }">登录后可补充或修正链接</RouterLink>
      <button v-if="!credits" type="button" class="text-btn" :disabled="loadingCredits" @click="showCredits">
        {{ loadingCredits ? "加载中…" : "查看本页录入者" }}
      </button>
      <ContributorsPanel v-else :contributors="credits" title="本页录入者" creator-badge-text="录入者" empty-text="当前页面暂无录入者" default-expanded />
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import ContributorsPanel from "./ContributorsPanel.vue";
import ContestProposalEditor from "./ContestProposalEditor.vue";
import CopyPublicLink from "./CopyPublicLink.vue";
import LocalImportPicker from "./LocalImportPicker.vue";
import { contestPath } from "../utils/publicLinks";
import EmptyErrorState from "./EmptyErrorState.vue";
import SkeletonBlock from "./SkeletonBlock.vue";
import { useRequestControllers } from "../composables/useRequestControllers";
import api, { isRequestCanceled } from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { usePracticeProgress } from "../composables/usePracticeProgress";
import {
  collapseSameContest, matchesProgress, practiceParams, publishedTeamLink,
  readPracticeFilters, referenceOptions, seriesOptions, stageOptions,
} from "../utils/practiceFilters";
import { extractApiError, formatDate } from "../utils/format";
import { safeScrollIntoView } from "../utils/motion";
import { bookmarkKey, contestReference } from "../utils/training";
import { sanitizeHref } from "../utils/url";

function safeExternalHref(url) {
  return sanitizeHref(url, { allowRelative: false });
}

const auth = useAuthStore();
const ui = useUiStore();
const route = useRoute();
const router = useRouter();
const requests = useRequestControllers();
const practiceSourceUrl =
  "https://github.com/hh2048/XCPC/tree/main/04%20-%20%E5%8E%86%E5%B9%B4XCPC%E8%B5%9B%E4%BA%8B%E8%A1%A5%E9%A2%98%E9%93%BE%E6%8E%A5%E6%95%B4%E7%90%86";
const taxonomy = reactive({ years: [] });
const filters = computed(() => readPracticeFilters(route.query));
const focusedPracticeId = computed(() => filters.value.practice);
const filterActive = computed(() => Object.keys(practiceParams(filters.value)).length > 0);
const keyword = ref(filters.value.search);
const rows = ref([]);
const total = ref(0);
const hasNext = ref(false);
const resultArea = ref(null);
const credits = ref(null);
const loadingCredits = ref(false);
const {
  items, statusFor, localItems, removeLocal, loading: loadingProgress, error: progressError,
  saving, refresh: refreshProgress, change, importOptions, importGuest,
} = usePracticeProgress();
const showCopies = ref(false);
const foldedRows = computed(() => {
  if (focusedPracticeId.value || filters.value.progress !== "all" || auth.isManager || progressError.value) {
    return rows.value;
  }
  return collapseSameContest(rows.value, statusFor);
});
const foldedCount = computed(() => rows.value.length - foldedRows.value.length);
const visibleRows = computed(() => showCopies.value ? rows.value : foldedRows.value);
watch([rows, () => route.fullPath], () => {
  if (route.name !== "competitions") return;
  const row = rows.value.find(item => String(item.id) === String(focusedPracticeId.value));
  const name = row ? [row.year, row.series?.toUpperCase(), row.displayName].join(" ") + " · " : "";
  document.title = name + "历年赛事 · AlgoWiki";
}, { immediate: true, flush: "post" });
const tabs = computed(() => [
  { key: "all", name: "全部赛事", count: null },
  { key: "saved", name: "我的收藏", count: items.value.length },
]);

function apply(changes) {
  const filtersToApply = { ...filters.value, page: 1, practice: "", ...changes };
  return router.replace({ query: { tab: route.query.tab, ...practiceParams(filtersToApply) } });
}

function submitClearedSearch() {
  if (!keyword.value) apply({ search: "" });
}

function resetFilters() {
  keyword.value = "";
  return router.replace({ query: { tab: route.query.tab } });
}

async function turnPage(offset) {
  await apply({ page: filters.value.page + offset });
  await nextTick();
  safeScrollIntoView(resultArea.value, { block: "start" });
}

async function toggleBookmark(row) {
  const removing = Boolean(statusFor(row));
  // The server accepts existing record types for compatibility with older clients.
  if (!await change({ ...row, short_name: row.displayName }, removing ? "" : "planned")) return;
  ui.success(removing ? "已取消收藏" : "已收藏赛事资料");
  if (filters.value.progress !== "all" && auth.isAuthenticated) await loadRows();
}

async function importGuestProgress(selection) {
  await importGuest(selection);
  if (filters.value.progress !== "all") await loadRows();
}

const loadingRows = ref(false);
const rowsError = ref("");
const removingRowId = ref(null);
const proposalEditor = ref(null);
const proposalDefaults = computed(() => ({
  year: Number(filters.value.year) || taxonomy.years[0] || new Date().getFullYear(),
  series: filters.value.series !== "all" ? filters.value.series : "icpc",
  stage: filters.value.stage !== "all" ? filters.value.stage : "regional",
}));

function labelOf(options, key) {
  return options.find((item) => item.key === key)?.name || key || "-";
}

function formatSource(row) {
  if (row.source_file === "user_proposal" && row.source_section === "user_submission") return "社区投稿";
  return [row.source_file, row.source_section].filter(Boolean).join(" / ");
}

const listParams = computed(() => {
  const params = practiceParams(filters.value);
  if (params.progress && !auth.isAuthenticated) {
    const ids = items.value.filter((item) => matchesProgress(item, params.progress)).map((item) => item.id);
    delete params.progress;
    params.ids = [...new Set(ids)].join(",");
  }
  return params;
});

async function loadTaxonomy() {
  const controller = requests.replace("taxonomy");
  try {
    const { data } = await api.get("/competition-practice-links/taxonomy/", {
      signal: controller.signal,
    });
    if (!requests.isCurrent("taxonomy", controller)) return;
    taxonomy.years = (Array.isArray(data?.years) ? data.years : []).map(Number).filter(Number.isFinite);
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("taxonomy", controller)) return;
    throw error;
  } finally {
    requests.release("taxonomy", controller);
  }
}

async function loadRows() {
  const controller = requests.replace("rows");
  loadingRows.value = true;
  rowsError.value = "";
  try {
    const params = listParams.value;
    const { data } = params.ids === ""
      ? { data: [] }
      : await api.get("/competition-practice-links/", {
        params: { ...params, view: "reader" },
        signal: controller.signal,
      });
    if (!requests.isCurrent("rows", controller)) return;
    const results = Array.isArray(data) ? data : data?.results || [];
    const matching = params.ids != null
      ? results.filter((row) => statusFor(row))
      : focusedPracticeId.value && route.query.source
        ? results.filter((row) => row.source_key === route.query.source)
        : results;
    rows.value = matching.map((row) => {
      const links = row.practice_display?.links ?? row.practice_links;
      const source = row.practice_display?.reference;
      const referenceUrl = safeExternalHref(source?.url);
      const reportUrl = safeExternalHref(source?.report?.url);
      const originalUrl = safeExternalHref(row.official_url);
      const [fullTitle, ...notes] = (row.official_name || "").split(/\r?\n/);
      const safeLinks = (Array.isArray(links) ? links : [])
        .map((link) => ({ label: link?.label || "查看资料", url: safeExternalHref(link?.url) }))
        .filter(link => link.url && link.url !== referenceUrl);
      return {
        ...row,
        fullTitle,
        titleNote: notes.join(" ").trim(),
        reference: referenceUrl ? { ...source, url: referenceUrl } : null,
        report: reportUrl ? { ...source.report, url: reportUrl } : null,
        otherSource: originalUrl !== referenceUrl && !safeLinks.some(link => link.url === originalUrl) ? originalUrl : "",
        displayName: row.practice_display?.title || row.short_name || row.official_name,
        supplement: safeExternalHref(row.practice_display?.source_url),
        displayNote: row.practice_display?.note ?? row.practice_links_note,
        teamLink: safeExternalHref(publishedTeamLink(row.organizer, safeLinks)),
        safeLinks,
      };
    });
    total.value = Number(data?.count ?? results.length) - (results.length - matching.length);
    hasNext.value = Boolean(data?.next);
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("rows", controller)) return;
    if (error?.response?.status === 404 && filters.value.page > 1) {
      await apply({ page: 1 });
      return;
    }
    hasNext.value = false;
    rows.value = [];
    rowsError.value = extractApiError(error, "请检查网络后重试。");
  } finally {
    if (requests.release("rows", controller)) {
      loadingRows.value = false;
    }
  }
}

async function showCredits() {
  const controller = requests.replace("credits");
  loadingCredits.value = true;
  try {
    const { data } = await api.get("/competition-practice-links/contributors/", { signal: controller.signal });
    if (requests.isCurrent("credits", controller)) credits.value = data;
  } catch (error) {
    if (!isRequestCanceled(error)) ui.error(extractApiError(error, "录入者暂时无法加载"));
  } finally {
    if (requests.release("credits", controller)) loadingCredits.value = false;
  }
}

async function reload() {
  await Promise.allSettled([loadRows(), loadTaxonomy(), refreshProgress(), ...(credits.value ? [showCredits()] : [])]);
}

async function removePracticeRow(row) {
  if (!auth.isManager || !row?.id || removingRowId.value) return;
  const label = row.short_name || row.official_name || `#${row.id}`;
  const confirmed = await ui.confirm({
    title: "删除赛事资料",
    message: proposalEditor.value?.isEditing(row.id) && proposalEditor.value.dirty
      ? `删除“${label}”也会放弃你尚未提交的修改。此操作不可撤销。`
      : `确认删除赛事资料“${label}”吗？此操作不可撤销。`,
    confirmText: "确认删除",
    cancelText: "保留",
    tone: "danger",
  });
  if (!confirmed) return;

  removingRowId.value = row.id;
  try {
    await api.delete(`/competition-practice-links/${row.id}/remove/`);
    rows.value = rows.value.filter((item) => item.id !== row.id);
    await refreshProgress();
    if (proposalEditor.value?.isEditing(row.id)) proposalEditor.value.clear();
    ui.success("赛事资料已删除");
    await Promise.all([
      loadTaxonomy(),
      loadRows(),
      ...(credits.value ? [showCredits()] : []),
    ]);
  } catch (error) {
    ui.error(extractApiError(error, "删除赛事资料失败"));
  } finally {
    removingRowId.value = null;
  }
}

watch(() => filters.value.search, (value) => { keyword.value = value; });

watch(
  [() => JSON.stringify(listParams.value), () => route.query.source, () => auth.user?.id],
  () => {
    showCopies.value = false;
    if (route.name === "competitions") loadRows();
  },
  { immediate: true }
);

onMounted(async () => {
  try {
    await loadTaxonomy();
  } catch (error) {
    ui.error(extractApiError(error, "年份筛选加载失败，请点击刷新"));
  }
});
</script>

<style scoped>
.practice-page { display: grid; gap: 14px; min-width: 0; }
.local-records { font-size: 14px; color: var(--text-soft); }
.local-records summary { cursor: pointer; width: fit-content; color: var(--accent); }
.local-records > div { display: flex; align-items: center; justify-content: space-between; padding: 6px 0; gap: 10px; border-bottom: 1px solid var(--hairline); }
.editor-actions, .practice-actions { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.practice-actions { justify-content: space-between; }
.practice-source { display: grid; gap: 5px; justify-items: start; font-size: 13px; color: var(--muted); }
.practice-source p { margin: 0; }
.practice-source a, .round-extra a, .back-link, .text-btn { color: var(--link); font-weight: 600; }
.practice-source a:hover, .round-extra a:hover, .back-link:hover, .text-btn:hover { text-decoration: underline; }
.text-btn { cursor: pointer; padding: 4px 0; border: 0; background: none; font-size: 14px; white-space: nowrap; }
.text-btn.remove { color: var(--danger); }
.practice-toolbar { display: grid; gap: 14px; min-width: 0; }
.queues { display: flex; gap: 20px; flex-wrap: wrap; border-bottom: 1px solid var(--hairline-strong); }
.queues button {
  background: none; cursor: pointer; padding: 8px 0; color: var(--text-soft);
  border: 0; margin-bottom: -1px; border-bottom: 3px solid transparent; font-weight: 600; font-size: 15px;
}
.queues button[aria-pressed=true] { color: var(--accent); border-color: currentColor; }
.queues span { font-size: 13px; font-variant-numeric: tabular-nums; }
.practice-search, .keyword, .filter-selects { display: flex; align-items: center; gap: 10px; }
.practice-search { flex-wrap: wrap; }
.keyword { flex: 1 1 300px; min-width: 0; max-width: 500px; }
.keyword input { flex: 1; min-width: 0; width: auto; }
.keyword button { flex: none; min-height: 42px; }
.filter-selects select { width: auto; min-width: 0; font-size: 14px; min-height: 42px; }
.results-summary { display: flex; align-items: center; min-height: 36px; flex-wrap: wrap; gap: 6px 16px; }
.results-summary strong { min-width: 8.5em; font-variant-numeric: tabular-nums; }
.results-summary span { font-size: 13px; color: var(--muted); }
.results-summary .show-copies { font-size: 14px; padding-inline: 0; min-height: 34px; justify-self: start; }
.practice-results { min-width: 0; scroll-margin-top: 90px; border: 1px solid var(--panel-border); background: var(--surface); border-radius: var(--radius-md); }
.practice-results[aria-busy="true"] { min-height: 52vh; padding: 20px; }
.row-head, .round {
  display: grid; grid-template-columns: 134px minmax(0,1.6fr) minmax(180px,1fr) 116px;
  gap: 20px; align-items: center; padding: 16px 22px;
}
.row-head { font-size: 13px; font-weight: 600; color: var(--text-soft); background: var(--surface-soft); padding-block: 12px; border-radius: var(--radius-md) var(--radius-md) 0 0; }
.round { border-top: 1px solid var(--hairline); }
.round-info { display: grid; gap: 3px; }
.round-info span, .no-links, .round-label { font-size: 13px; color: var(--muted); }
.round-detail { min-width: 0; overflow-wrap: anywhere; }
.round-detail summary { cursor: pointer; color: var(--text-strong); }
.round-detail summary:hover { color: var(--accent); }
.round-detail summary::marker { color: var(--text-quiet); font-size: .76em; }
.round-label { display: block; margin-top: 3px; }
.source-copy {
  display: block; margin-top: 9px; padding: 7px 10px; text-align: start; text-decoration: none;
  font-size: 14px; font-weight: 400; color: var(--text); line-height: 1.65; overflow-wrap: anywhere;
  border-left: 3px solid var(--accent); border-radius: 0 6px 6px 0; background: var(--surface-soft);
}
.source-copy--review { color: var(--surface-warning-text); background: var(--surface-warning); border-color: currentColor; }
.round-detail:not([open]) .round-label { text-overflow: ellipsis; overflow: hidden; white-space: nowrap; }
.round-extra { padding-top: 8px; color: var(--text-soft); font-size: 14px; }
.round-extra p { margin: 4px 0; }
.round-links { min-width: 0; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.round-links a {
  display: inline-flex; align-items: center; gap: 5px; border-radius: 8px;
  color: var(--accent); background: var(--accent-soft); padding: 7px 12px; font-size: 14px;
  font-weight: 600; overflow-wrap: anywhere; min-height: 36px;
}
.round-links a:hover { text-decoration: underline; }
.round-links .source-link { background: var(--surface-soft); border: 1px solid var(--hairline-strong); color: var(--text-strong); }
.round-links .review-note { padding: 6px 9px; background: var(--surface-warning); color: var(--surface-warning-text); font-size: 13px; border-radius: 6px; }
.round-links small { flex: 1 1 100%; color: var(--text-soft); font-size: 13px; overflow-wrap: anywhere; }
.bookmark-round {
  display: inline-flex; gap: 7px; align-items: center; justify-content: center;
  color: var(--text-soft); background: var(--button-bg); border: 1px solid var(--button-border);
  font-weight: 600; min-height: 40px; padding: 7px 10px; font-size: 14px; border-radius: 9px; width: 100%; cursor: pointer;
}
.bookmark-round:hover { color: var(--accent); border-color: var(--accent); }
.bookmark-round[aria-pressed="true"] { color: var(--accent); background: var(--accent-soft); }
.practice-page :disabled { cursor: not-allowed; opacity: .6; }
.practice-pagination { display: flex; align-items: center; justify-content: center; gap: 18px; font-size: 14px; }
@media (max-width: 850px) {
  .row-head { display: none; }
  .round { grid-template-columns: minmax(0,1fr) 112px; gap: 10px; padding: 15px 16px; }
  .round:nth-child(2) { border-top: 0; }
  .round-info { display: flex; align-items: center; gap: 8px; }
  .round-info strong { font-size: 14px; }
  .round-detail { grid-column: 1 / -1; grid-row: 2; }
  .round-links { grid-column: 1 / -1; grid-row: 3; }
  .bookmark-cell { grid-column: 2; grid-row: 1; }
  .keyword { max-width: none; }
}
@media (max-width: 620px) {
  .practice-page, .practice-toolbar { gap: 10px; }
  .queues { gap: 5px 14px; }
  .queues button { font-size: 14px; }
  .queues button:not([aria-pressed="true"]) span { display: none; }
  .practice-search { gap: 7px; }
  .keyword { gap: 7px; flex-basis: 100%; }
  .keyword input { font-size: 14px; }
  .filter-selects { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); width: 100%; gap: 6px; }
  .filter-selects .select { width: 100%; }
  .filter-selects select { flex: 1 1 0; padding: 6px; font-size: 13px; }
  .results-summary { display: grid; grid-template-columns: max-content 1fr; gap: 2px 10px; }
  .results-summary strong { min-width: 0; font-size: 15px; display: flex; align-items: center; min-height: 36px; }
  .results-summary span { grid-column: 1 / -1; }
  .results-summary .show-copies { grid-area: 1 / 2; white-space: normal; text-align: left; line-height: 1.35; }
  .practice-actions { gap: 5px 8px; align-items: start; }
  .practice-actions .editor-actions { min-height: 36px; }
  .round { padding: 12px; }
  .round-info { flex-wrap: wrap; gap: 2px 8px; }
  .round-links a { min-height: 40px; }
}
@media (max-width: 640px) {
  .practice-toolbar { padding: 0; }

  .practice-actions {
    width: 100%;
  }

}
</style>
