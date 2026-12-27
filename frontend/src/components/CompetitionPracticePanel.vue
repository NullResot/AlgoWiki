<template>
  <section class="practice-page">
    <section class="card practice-toolbar">
      <div class="practice-filter-block">
        <label>年份</label>
        <div class="chips">
          <UButton variant="outline" color="neutral" size="sm"
            v-for="year in yearOptions"
            :key="`practice-year-${year}`"
            type="button"
            class="btn btn-mini"
            :class="{ 'btn-accent': String(year) === String(filters.year) }"
            @click="filters.year = year"
          >
            {{ year === FILTER_ALL ? "全部" : year }}
          </UButton>
        </div>
      </div>
      <div class="practice-filter-block">
        <label>赛事体系</label>
        <div class="chips">
          <UButton variant="outline" color="neutral" size="sm"
            v-for="item in seriesOptions"
            :key="`practice-series-${item.key}`"
            type="button"
            class="btn btn-mini"
            :class="{ 'btn-accent': item.key === filters.series }"
            @click="filters.series = item.key"
          >
            {{ item.name }}
          </UButton>
        </div>
      </div>
      <div class="practice-filter-block">
        <label>赛事类型</label>
        <div class="chips">
          <UButton variant="outline" color="neutral" size="sm"
            v-for="item in stageOptions"
            :key="`practice-stage-${item.key}`"
            type="button"
            class="btn btn-mini"
            :class="{ 'btn-accent': item.key === filters.stage }"
            @click="filters.stage = item.key"
          >
            {{ item.name }}
          </UButton>
        </div>
      </div>
      <div class="practice-actions">
        <input v-if="!focusedPracticeId" v-model="practiceQuery" type="search" class="practice-search" placeholder="搜索赛事名称或承办方" aria-label="搜索赛事名称或承办方" />
        <UButton variant="outline" color="neutral" type="button" class="btn" :disabled="loadingRows" @click="loadRows">
          {{ loadingRows ? "刷新中..." : "刷新" }}
        </UButton>
        <UButton v-if="auth.isAuthenticated" type="button" class="btn btn-accent" @click="toggleNewProposal">
          {{ showProposalForm && !proposalForm.target_entry ? "收起新增表单" : "提交新增条目" }}
        </UButton>
      </div>
    </section>

    <section v-if="focusedPracticeId" class="card practice-focus-banner">
      <div class="practice-focus-copy">
        <strong class="tabular-nums">当前聚焦单条补题记录 #{{ focusedPracticeId }}</strong>
        <span class="meta">仅展示该指定条目，如需浏览全部筛选列表可一键切回。</span>
      </div>
      <UButton variant="outline" color="neutral" type="button" class="btn btn-sm" @click="clearFocusedPractice">查看全部</UButton>
    </section>

    <section class="practice-summary meta">
      <span aria-live="polite">共 {{ visibleRows.length }} 条记录</span>
      <a class="practice-source-link" :href="safeExternalHref(practiceSourceUrl) || undefined"
        target="_blank" rel="noopener noreferrer">数据源 · hh2048</a>
      <span v-if="!auth.isAuthenticated">登录后可提交新增或修改申请</span>
      <ContributorsPanel
        :contributors="practicePageContributors"
        title="本页录入者"
        creator-badge-text="录入者"
        empty-text="当前页面暂无录入者"
      />
    </section>

    <section v-if="auth.isManager" class="card practice-review">
      <header class="review-head">
        <div>
          <h3>待审核申请</h3>
          <p class="meta">当前还有 {{ proposals.length }} 条补题链接申请等待处理。</p>
        </div>
        <UButton variant="outline" color="neutral" type="button" class="btn" :disabled="loadingProposals" @click="loadProposals">
          {{ loadingProposals ? "刷新中..." : "刷新" }}
        </UButton>
      </header>
      <p v-if="loadingProposals" class="meta state-line">审核列表加载中...</p>
      <p v-else-if="proposals.length === 0" class="meta state-line">当前没有待审核的补题链接申请。</p>
      <div v-else class="review-list">
        <article v-for="item in proposals" :key="`proposal-${item.id}`" class="review-row">
          <strong>{{ item.proposed_short_name }}</strong>
          <p class="meta">{{ item.proposer?.username || "-" }} · {{ item.proposed_year }} · {{ labelOf(seriesOptions, item.proposed_series) }} · {{ labelOf(stageOptions, item.proposed_stage) }}</p>
          <p class="meta" v-if="item.target_entry_summary">目标条目：{{ item.target_entry_summary }}</p>
          <pre class="proposal-preview">{{ item.practice_links_text || "-" }}</pre>
          <p class="meta">说明：{{ item.reason || "-" }}</p>
          <UTextarea variant="none" v-model="reviewNotes[item.id]" class="field-shell" :ui="{ base: 'textarea' }" placeholder="审核备注（可选）" />
          <div class="editor-actions">
            <UButton type="button" class="btn btn-accent" :disabled="reviewingProposalId === item.id" @click="reviewProposal(item, 'approve')">
              {{ reviewingProposalId === item.id ? "处理中..." : "通过" }}
            </UButton>
            <UButton variant="outline" color="neutral" type="button" class="btn" :disabled="reviewingProposalId === item.id" @click="reviewProposal(item, 'reject')">驳回</UButton>
          </div>
        </article>
      </div>
    </section>

    <Transition name="aw-collapse">
      <form v-if="auth.isAuthenticated && showProposalForm" ref="proposalEditorRef" class="card practice-editor" @submit.prevent="submitProposal">
        <header class="practice-editor-head">
          <div>
            <h3>{{ proposalForm.target_entry ? "提交修改申请" : "提交新增申请" }}</h3>
            <p class="meta">
              {{ proposalForm.target_entry ? "当前申请将修改指定表格项。" : "当前申请将新增一条补题链接记录。" }}
            </p>
          </div>
          <div class="editor-actions">
            <UButton variant="outline" color="neutral" size="sm" type="button" class="btn btn-mini" :disabled="savingProposal" @click="confirmResetProposalForm">清空表单</UButton>
            <UButton variant="outline" color="neutral" size="sm" type="button" class="btn btn-mini" :disabled="savingProposal" @click="closeProposalForm">收起</UButton>
          </div>
        </header>

        <div class="practice-editor-grid">
          <UInput variant="none" v-model.number="proposalForm.proposed_year" class="field-shell" :ui="{ base: 'input' }" type="number" min="2000" max="2099" placeholder="年份" required />
          <FieldSelect v-model="proposalForm.proposed_series" class="select"
            :items="[...(seriesOptions.slice(1)).map(item => ({ label: (item.name), value: item.key }))]" />
          <FieldSelect v-model="proposalForm.proposed_stage" class="select"
            :items="[...(stageOptions.slice(1)).map(item => ({ label: (item.name), value: item.key }))]" />
          <UInput variant="none" v-model.trim="proposalForm.proposed_short_name" class="field-shell" :ui="{ base: 'input' }" placeholder="简称 *" required />
          <UInput variant="none" v-model.trim="proposalForm.proposed_official_name" class="field-shell" :ui="{ base: 'input proposal-span-2' }" placeholder="官方名称 *" required />
          <UInput variant="none" v-model.trim="proposalForm.proposed_official_url" class="field-shell" :ui="{ base: 'input' }" placeholder="官方链接（可选）" />
          <UInput variant="none" v-model="proposalForm.proposed_event_date" class="field-shell" :ui="{ base: 'input' }" type="date" aria-label="举办日期" title="举办日期" />
          <UInput variant="none" v-model.trim="proposalForm.proposed_event_date_text" class="field-shell" :ui="{ base: 'input' }" placeholder="显示日期（可选）" />
          <UInput variant="none" v-model.trim="proposalForm.proposed_organizer" class="field-shell" :ui="{ base: 'input proposal-span-2' }" placeholder="承办/备注（可选）" />
        </div>

        <UTextarea variant="none"
          v-model="proposalForm.proposed_practice_links_text"
          class="field-shell" :ui="{ base: 'textarea practice-textarea' }"
          placeholder="补题链接，每行一条；例如：QOJ https://qoj.ac/contest/1234" />
        <UTextarea variant="none" v-model="proposalForm.reason" class="field-shell" :ui="{ base: 'textarea' }" placeholder="修改说明（可选）" />

        <div class="editor-actions">
          <UButton type="submit" class="btn btn-accent" :disabled="savingProposal">
            {{ savingProposal ? "提交中..." : "提交申请" }}
          </UButton>
          <UButton variant="outline" color="neutral" v-if="proposalForm.target_entry" type="button" class="btn" :disabled="savingProposal" @click="openNewProposal">
            改为新增条目
          </UButton>
        </div>
      </form>
    </Transition>
    <section class="card practice-table-wrap" :class="{ 'is-loading': loadingRows && rows.length }">
      <SkeletonBlock v-if="loadingRows && !rows.length" :lines="5" :line-height="18" label="正在加载补题链接总表" class="state-line" />
      <EmptyErrorState
        v-else-if="rowsError && !rows.length"
        tone="error"
        title="补题链接加载失败"
        :description="rowsError"
        action-label="重新加载"
        :busy="loadingRows"
        class="state-line"
        @action="loadRows"
      />
      <EmptyErrorState
        v-else-if="rows.length === 0"
        title="当前筛选条件下暂无补题链接记录"
        description="尝试切换年份、赛事体系或重置关注条件。"
        :action-label="focusedPracticeId ? '查看全部' : ''"
        class="state-line"
        @action="clearFocusedPractice"
      />
      <EmptyErrorState v-else-if="!visibleRows.length" title="未找到匹配的赛事"
        description="试试赛事简称或承办学校名称。" action-label="清空搜索" @action="practiceQuery = ''" />
      <table v-else class="practice-table">
        <thead>
          <tr>
            <th>赛事</th>
            <th>年份与类型</th>
            <th>举办时间与承办方</th>
            <th>补题链接</th>
            <th>来源</th>
            <th v-if="auth.isAuthenticated">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in visibleRows"
            :key="`practice-${row.id}`"
            :class="{ 'practice-row--focused': Number(row.id) === Number(focusedPracticeId) }"
          >
            <td class="practice-official-cell" data-label="赛事">
              <strong>{{ row.short_name }}</strong>
              <a
                v-if="safeExternalHref(row.official_url)"
                :href="safeExternalHref(row.official_url)"
                target="_blank"
                rel="noopener noreferrer"
                class="table-link"
              >
                {{ row.official_name || row.official_url }}
              </a>
              <span v-else>{{ row.official_name || "-" }}</span>
            </td>
            <td data-label="年份与类型">{{ row.year }} · {{ labelOf(seriesOptions, row.series) }}
              {{ labelOf(stageOptions, row.stage) }}</td>
            <td class="tabular-nums" data-label="举办时间">{{ row.event_date_text || formatDate(row.event_date) }}
              <span v-if="row.organizer" class="meta">{{ row.organizer }}</span>
            </td>
            <td data-label="补题链接">
              <div v-if="Array.isArray(row.practice_links) && row.practice_links.length" class="practice-links">
                <template v-for="(link, index) in row.practice_links" :key="`${row.id}-link-${index}`">
                  <a
                    v-if="safeExternalHref(link.url)"
                    :href="safeExternalHref(link.url)"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="table-link"
                  >
                    {{ link.label || link.url }}
                  </a>
                  <span v-else>{{ link.label || link.url }}</span>
                </template>
              </div>
              <span v-else-if="!row.practice_links_note" class="meta">暂无链接</span>
              <span v-if="row.practice_links_note && !/^[，,、。\s]+$/.test(row.practice_links_note)" class="meta">{{ row.practice_links_note }}</span>
            </td>
            <td data-label="来源">{{ formatSource(row) }}</td>
            <td v-if="auth.isAuthenticated" data-label="操作">
              <div class="practice-row-actions">
                <UButton variant="outline" color="neutral" size="sm" type="button" class="btn btn-mini" @click="startProposal(row)">提交修改</UButton>
                <UButton color="error" size="sm"
                  v-if="auth.isManager"
                  type="button"
                  class="btn btn-mini btn-danger"
                  :disabled="removingRowId === row.id"
                  @click="removePracticeRow(row)"
                >
                  {{ removingRowId === row.id ? "删除中..." : "删除" }}
                </UButton>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </section>

  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import ContributorsPanel from "./ContributorsPanel.vue";
import EmptyErrorState from "./EmptyErrorState.vue";
import SkeletonBlock from "./SkeletonBlock.vue";
import { useRequestControllers } from "../composables/useRequestControllers";
import api, { isRequestCanceled } from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { aggregateCreatorContributors } from "../utils/contributors";
import { extractApiError, formatDate } from "../utils/format";
import { safeScrollIntoView } from "../utils/motion";
import { sanitizeHref } from "../utils/url";

function safeExternalHref(url) {
  return sanitizeHref(url, { allowRelative: false });
}

const auth = useAuthStore();
const ui = useUiStore();
const route = useRoute();
const router = useRouter();
const requests = useRequestControllers();
const FILTER_ALL = "all";
const practiceSourceUrl =
  "https://github.com/hh2048/XCPC/tree/main/04%20-%20%E5%8E%86%E5%B9%B4XCPC%E8%B5%9B%E4%BA%8B%E8%A1%A5%E9%A2%98%E9%93%BE%E6%8E%A5%E6%95%B4%E7%90%86";
const seriesOptions = [
  { key: FILTER_ALL, name: "全部" },
  { key: "icpc", name: "ICPC" },
  { key: "ccpc", name: "CCPC" },
];
const stageOptions = [
  { key: FILTER_ALL, name: "全部" },
  { key: "network", name: "网络赛" },
  { key: "regional", name: "区域赛" },
  { key: "invitational", name: "邀请赛" },
  { key: "provincial", name: "省赛" },
];

const taxonomy = reactive({ count: 0, years: [], sources: [] });
const filters = reactive({ year: FILTER_ALL, series: FILTER_ALL, stage: FILTER_ALL });
const rows = ref([]);
const practiceQuery = ref("");
const visibleRows = computed(() => {
  const query = practiceQuery.value.trim().toLowerCase();
  if (!query || focusedPracticeId.value) return rows.value;
  return rows.value.filter(row => [row.short_name, row.official_name, row.organizer]
    .some(value => String(value || "").toLowerCase().includes(query)));
});
const allPracticeRows = ref([]);
const focusedPracticeId = ref("");
const proposals = ref([]);
const loadingRows = ref(false);
const rowsError = ref("");
const loadingProposals = ref(false);
const savingProposal = ref(false);
const showProposalForm = ref(false);
const reviewingProposalId = ref(null);
const removingRowId = ref(null);
const proposalEditorRef = ref(null);
const reviewNotes = reactive({});
const proposalForm = reactive({
  target_entry: "",
  proposed_year: new Date().getFullYear(),
  proposed_series: "icpc",
  proposed_stage: "regional",
  proposed_short_name: "",
  proposed_official_name: "",
  proposed_official_url: "",
  proposed_event_date: "",
  proposed_event_date_text: "",
  proposed_organizer: "",
  proposed_practice_links_text: "",
  reason: "",
});

const yearOptions = computed(() => [FILTER_ALL, ...taxonomy.years]);
const practicePageContributors = computed(() =>
  aggregateCreatorContributors(allPracticeRows.value, { userKey: "created_by" }),
);

function labelOf(options, key) {
  return options.find((item) => item.key === key)?.name || key || "-";
}

function formatSource(row) {
  return [row.source_file, row.source_section].filter(Boolean).join(" / ") || "-";
}

function nextPageFromUrl(value) {
  if (!value) return null;
  try {
    const parsed = new URL(value, window.location.origin);
    const page = Number(parsed.searchParams.get("page"));
    return Number.isFinite(page) && page > 0 ? page : null;
  } catch {
    return null;
  }
}

async function fetchAll(path, params = {}, signal) {
  const result = [];
  let page = 1;
  while (page) {
    const { data } = await api.get(path, { params: { ...params, page }, signal });
    if (Array.isArray(data)) {
      result.push(...data);
      break;
    }
    result.push(...(Array.isArray(data?.results) ? data.results : []));
    page = nextPageFromUrl(data?.next);
  }
  return result;
}

function getErrorText(error, fallback) {
  const payload = error?.response?.data;
  if (typeof payload?.detail === "string") return payload.detail;
  if (typeof payload === "string") return payload;
  return fallback;
}

function buildParams() {
  if (focusedPracticeId.value) {
    return { practice: focusedPracticeId.value };
  }
  const params = {};
  if (filters.year !== FILTER_ALL) params.year = Number(filters.year);
  if (filters.series !== FILTER_ALL) params.series = filters.series;
  if (filters.stage !== FILTER_ALL) params.stage = filters.stage;
  return params;
}

async function loadTaxonomy() {
  const controller = requests.replace("taxonomy");
  try {
    const { data } = await api.get("/competition-practice-links/taxonomy/", {
      signal: controller.signal,
    });
    if (!requests.isCurrent("taxonomy", controller)) return;
    taxonomy.count = Number(data?.count || 0);
    taxonomy.years = (Array.isArray(data?.years) ? data.years : []).map(Number).filter(Number.isFinite);
    taxonomy.sources = Array.isArray(data?.sources) ? data.sources : [];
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
    const nextRows = await fetchAll("/competition-practice-links/", buildParams(), controller.signal);
    if (!requests.isCurrent("rows", controller)) return;
    rows.value = nextRows;
    if (
      !focusedPracticeId.value &&
      filters.year === FILTER_ALL &&
      filters.series === FILTER_ALL &&
      filters.stage === FILTER_ALL
    ) {
      allPracticeRows.value = nextRows;
    }
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("rows", controller)) return;
    const msg = extractApiError(error, "补题链接加载失败");
    rowsError.value = msg;
    if (!rows.value.length) {
      ui.error(msg);
    }
  } finally {
    if (requests.release("rows", controller)) {
      loadingRows.value = false;
    }
  }
}

async function loadAllPracticeContributorRows() {
  const controller = requests.replace("all-practice-contributors");
  try {
    const nextRows = await fetchAll(
      "/competition-practice-links/",
      {},
      controller.signal,
    );
    if (!requests.isCurrent("all-practice-contributors", controller)) return;
    allPracticeRows.value = nextRows;
  } catch (error) {
    if (
      isRequestCanceled(error) ||
      !requests.isCurrent("all-practice-contributors", controller)
    ) {
      return;
    }
    allPracticeRows.value = [];
  } finally {
    requests.release("all-practice-contributors", controller);
  }
}

function resetProposalForm() {
  proposalForm.target_entry = "";
  proposalForm.proposed_year = Number(filters.year) || taxonomy.years[0] || new Date().getFullYear();
  proposalForm.proposed_series = filters.series !== FILTER_ALL ? filters.series : "icpc";
  proposalForm.proposed_stage = filters.stage !== FILTER_ALL ? filters.stage : "regional";
  proposalForm.proposed_short_name = "";
  proposalForm.proposed_official_name = "";
  proposalForm.proposed_official_url = "";
  proposalForm.proposed_event_date = "";
  proposalForm.proposed_event_date_text = "";
  proposalForm.proposed_organizer = "";
  proposalForm.proposed_practice_links_text = "";
  proposalForm.reason = "";
}

function hasProposalDraft() {
  return Boolean(
    String(proposalForm.proposed_short_name || "").trim() ||
      String(proposalForm.proposed_official_name || "").trim() ||
      String(proposalForm.proposed_practice_links_text || "").trim() ||
      String(proposalForm.reason || "").trim(),
  );
}

async function confirmResetProposalForm() {
  if (hasProposalDraft()) {
    const confirmed = await ui.confirm({
      title: "清空补题申请表单",
      message: "确认清空当前填写的补题申请内容吗？",
      confirmText: "清空",
      cancelText: "继续填写",
      tone: "danger",
    });
    if (!confirmed) return;
  }
  resetProposalForm();
}

function toggleNewProposal() {
  if (showProposalForm.value && !proposalForm.target_entry) {
    showProposalForm.value = false;
    return;
  }
  openNewProposal();
}

function closeProposalForm() {
  showProposalForm.value = false;
}

function openNewProposal() {
  resetProposalForm();
  showProposalForm.value = true;
  nextTick(() => safeScrollIntoView(proposalEditorRef.value, { behavior: "smooth", block: "start" }));
}

function startProposal(row) {
  proposalForm.target_entry = row.id;
  proposalForm.proposed_year = row.year || taxonomy.years[0] || new Date().getFullYear();
  proposalForm.proposed_series = row.series || "icpc";
  proposalForm.proposed_stage = row.stage || "regional";
  proposalForm.proposed_short_name = row.short_name || "";
  proposalForm.proposed_official_name = row.official_name || "";
  proposalForm.proposed_official_url = row.official_url || "";
  proposalForm.proposed_event_date = row.event_date || "";
  proposalForm.proposed_event_date_text = row.event_date_text || "";
  proposalForm.proposed_organizer = row.organizer || "";
  proposalForm.proposed_practice_links_text = row.practice_links_text || "";
  proposalForm.reason = "";
  showProposalForm.value = true;
  nextTick(() => safeScrollIntoView(proposalEditorRef.value, { behavior: "smooth", block: "start" }));
}

async function clearFocusedPractice() {
  if (!focusedPracticeId.value) return;
  const nextQuery = { ...route.query };
  delete nextQuery.practice;
  await router.replace({ query: nextQuery });
}

async function submitProposal() {
  if (!proposalForm.proposed_short_name.trim() || !proposalForm.proposed_official_name.trim()) {
    ui.info("请填写简称和官方名称。");
    return;
  }
  savingProposal.value = true;
  try {
    await api.post("/competition-practice-proposals/", {
      ...proposalForm,
      target_entry: proposalForm.target_entry ? Number(proposalForm.target_entry) : null,
      proposed_year: Number(proposalForm.proposed_year),
      proposed_short_name: proposalForm.proposed_short_name.trim(),
      proposed_official_name: proposalForm.proposed_official_name.trim(),
      proposed_official_url: proposalForm.proposed_official_url.trim(),
      proposed_event_date: proposalForm.proposed_event_date || null,
      proposed_event_date_text: proposalForm.proposed_event_date_text.trim(),
      proposed_organizer: proposalForm.proposed_organizer.trim(),
      reason: proposalForm.reason.trim(),
    });
    ui.success("补题链接申请已提交，等待管理员审核。");
    resetProposalForm();
    showProposalForm.value = false;
    if (auth.isManager) await loadProposals();
  } catch (error) {
    ui.error(extractApiError(error, "补题链接申请提交失败"));
  } finally {
    savingProposal.value = false;
  }
}

async function loadProposals() {
  if (!auth.isManager) return;
  const controller = requests.replace("proposals");
  loadingProposals.value = true;
  try {
    const nextRows = await fetchAll("/competition-practice-proposals/", { status: "pending" }, controller.signal);
    if (!requests.isCurrent("proposals", controller)) return;
    proposals.value = nextRows;
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("proposals", controller)) return;
    proposals.value = [];
    ui.error(getErrorText(error, "审核列表加载失败"));
  } finally {
    if (requests.release("proposals", controller)) {
      loadingProposals.value = false;
    }
  }
}

async function reviewProposal(item, action) {
  if (!item?.id || reviewingProposalId.value) return;
  reviewingProposalId.value = item.id;
  try {
    await api.post(`/competition-practice-proposals/${item.id}/${action}/`, {
      review_note: reviewNotes[item.id] || "",
    });
    ui.success(action === "approve" ? "申请已通过" : "申请已驳回");
    delete reviewNotes[item.id];
    await Promise.all([
      loadTaxonomy(),
      loadRows(),
      ...(focusedPracticeId.value ? [loadAllPracticeContributorRows()] : []),
      loadProposals(),
    ]);
  } catch (error) {
    ui.error(extractApiError(error, "审核失败"));
  } finally {
    reviewingProposalId.value = null;
  }
}

async function removePracticeRow(row) {
  if (!auth.isManager || !row?.id || removingRowId.value) return;
  const label = row.short_name || row.official_name || `#${row.id}`;
  const confirmed = await ui.confirm({
    title: "删除补题条目",
    message: `确认删除补题条目“${label}”吗？此操作不可撤销。`,
    confirmText: "确认删除",
    cancelText: "保留",
    tone: "danger",
  });
  if (!confirmed) return;

  removingRowId.value = row.id;
  try {
    await api.delete(`/competition-practice-links/${row.id}/remove/`);
    rows.value = rows.value.filter((item) => item.id !== row.id);
    allPracticeRows.value = allPracticeRows.value.filter((item) => item.id !== row.id);
    if (String(proposalForm.target_entry || "") === String(row.id)) {
      resetProposalForm();
    }
    ui.success("补题条目已删除");
    await Promise.all([
      loadTaxonomy(),
      loadRows(),
      ...(focusedPracticeId.value ? [loadAllPracticeContributorRows()] : []),
      auth.isManager ? loadProposals() : Promise.resolve(),
    ]);
  } catch (error) {
    ui.error(extractApiError(error, "删除补题条目失败"));
  } finally {
    removingRowId.value = null;
  }
}

function syncFocusedPracticeFromRoute() {
  const value = String(route.query.practice || "").trim();
  focusedPracticeId.value = /^\d+$/.test(value) ? value : "";
}

watch(() => [filters.year, filters.series, filters.stage], () => loadRows());

watch(
  () => route.query.practice,
  () => {
    syncFocusedPracticeFromRoute();
    loadRows();
  },
);

onMounted(async () => {
  syncFocusedPracticeFromRoute();
  try {
    await Promise.all([
      loadTaxonomy(),
      loadRows(),
      ...(focusedPracticeId.value ? [loadAllPracticeContributorRows()] : []),
    ]);
    resetProposalForm();
    if (auth.isManager) await loadProposals();
  } catch (error) {
    ui.error(extractApiError(error, "补题链接页面加载失败"));
  }
});
</script>

<style scoped>
.practice-page,
.practice-toolbar,
.practice-meta,
.practice-contributors-card,
.practice-editor,
.practice-review {
  display: grid;
  gap: 12px;
}

.practice-toolbar,
.practice-meta,
.practice-contributors-card,
.practice-login-note,
.practice-review,
.practice-editor {
  padding: 14px;
}

.practice-filter-block,
.practice-source {
  display: grid;
  gap: 6px;
}

.practice-filter-block label {
  font-size: 13px;
  color: var(--ui-text-muted);
}

.chips,
.practice-actions,
.editor-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.practice-source-link {
  color: var(--ui-primary);
  text-decoration: underline;
  text-underline-offset: 2px;
  word-break: break-word;
}

.practice-source-link:visited,
.table-link:visited {
  color: var(--ui-primary);
}

.practice-row-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.table-link {
  color: var(--ui-primary);
  text-decoration: underline;
  text-underline-offset: 2px;
  word-break: break-word;
}

.practice-editor-head,
.review-head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: flex-start;
}

.practice-editor-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.proposal-span-2 {
  grid-column: span 2;
}

.practice-textarea {
  min-height: 150px;
}

.practice-table-wrap {
  padding: 8px 12px 12px;
  overflow-x: auto;
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.practice-table-wrap.is-loading {
  opacity: 0.56;
  pointer-events: none;
}

.practice-focus-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-color: color-mix(in srgb, var(--ui-primary) 36%, var(--ui-border));
  background: color-mix(in srgb, var(--ui-primary) 8%, var(--ui-bg));
}

.practice-focus-copy {
  display: grid;
  gap: 2px;
}

.practice-page .practice-table-wrap {padding:0;border-radius:12px;box-shadow:none}
.practice-table {width:100%;border-collapse:collapse;font-size:14px}
.practice-table :is(th,td) {text-align:left;padding:14px;overflow-wrap:anywhere}
.practice-table th {font-size:13px;background:var(--ui-bg-muted);color:var(--ui-text-muted);white-space:nowrap}
.practice-table td {border-top:1px solid var(--ui-border)}
.practice-table tr:hover {background:var(--ui-bg-muted)}
.practice-table .practice-row--focused {background:var(--ui-color-primary-50)}
.practice-official-cell {width:34%}
.practice-official-cell strong,.practice-table td>.meta {display:block}
.practice-official-cell strong {font-size:15px;margin-bottom:4px}
.practice-official-cell :is(a,span),.practice-table .meta {color:var(--ui-text-muted);font-size:13px}
.practice-official-cell a:hover {color:var(--ui-primary-text);text-decoration:underline}
.practice-table .practice-links {display:flex;flex-wrap:wrap;gap:6px}
.practice-links .table-link {padding:3px 8px;border-radius:6px;background:var(--ui-color-primary-50);color:var(--ui-primary-text);font-weight:600}
.practice-links .table-link:hover {text-decoration:underline}
.practice-page .practice-toolbar {border-radius:12px;box-shadow:none;gap:10px}
.practice-filter-block {grid-template-columns:64px 1fr;align-items:baseline}
.chips {gap:4px}
.chips .btn {background:transparent;box-shadow:none;border:1px solid transparent;color:var(--ui-text-toned);padding:4px 8px}
.chips .btn:hover {background:var(--ui-bg-muted)}
.chips .btn.btn-accent {color:var(--ui-primary-text);background:var(--ui-color-primary-50);border-color:var(--ui-color-primary-100)}
.practice-summary {display:flex;align-items:center;gap:8px 16px;flex-wrap:wrap;font-size:13px}
.practice-summary .practice-source-link {color:var(--ui-primary-text)}
.practice-actions .practice-search {flex:1;min-width:145px;font:inherit;font-size:14px;border:1px solid var(--ui-border-accented);border-radius:8px;padding:8px 12px;color:var(--ui-text);background:var(--ui-bg)}
.practice-search:focus {outline:2px solid var(--ui-primary);outline-offset:1px}
.practice-table td:nth-child(2) {width:15%}
.practice-table td:nth-child(5) {width:18%;color:var(--ui-text-muted);font-size:13px}
.practice-actions {padding-top:10px;border-top:1px solid var(--ui-border)}
.practice-links,
.review-list {
  display: grid;
  gap: 6px;
}

.review-row {
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-lg);
  background: var(--ui-bg);
  padding: 12px;
  display: grid;
  gap: 8px;
}

.proposal-preview {
  margin: 0;
  padding: 10px;
  border-radius: var(--radius-lg);
  border: 1px solid var(--content-code-border);
  background: linear-gradient(180deg, var(--content-code-bg-top), var(--content-code-bg));
  color: var(--content-code-text);
  font-family: var(--font-mono);
  box-shadow: var(--content-code-shadow);
  white-space: pre-wrap;
  line-height: 1.6;
}

@media (max-width: 1100px) {
  .practice-editor-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 880px) {
  .practice-table,.practice-table tbody {display:block}
  .practice-table thead {display:none}
  .practice-table tr {display:grid;gap:6px;padding:14px}
  .practice-table tr+tr {border-top:1px solid var(--ui-border)}
  .practice-table tr td:nth-child(n) {border:0;padding:0;width:auto;font-size:13px}
  .practice-table td[data-label="来源"] {color:var(--ui-text-muted);font-size:12px}
  .practice-table td[data-label="来源"]::before {content:"来源 · "}
  .practice-table td>.meta {display:inline;margin-left:4px}
}
@media (max-width: 640px) {
  .practice-filter-block {grid-template-columns:54px 1fr}
  .chips .btn {padding:3px 6px}
  .practice-editor-grid {grid-template-columns:1fr}
  .proposal-span-2 {grid-column:auto}
  .practice-editor-head,.review-head {flex-direction:column}
}
</style>
