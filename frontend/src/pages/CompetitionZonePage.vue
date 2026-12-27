<template>
  <section class="competition-zone">
    <CompetitionTabs :active="activeTab" />
    <header v-if="activeBuiltinView !== 'tricks' || !Number(route.query.trick)" class="zone-header">
      <h1>{{ activeSection?.title || "赛事专区" }}</h1>
      <section
        v-if="!['calendar', 'practice'].includes(activeBuiltinView)"
        class="zone-description markdown"
        v-html="activeSectionDescriptionHtml"
      ></section>
    </header>

    <section v-if="activeBuiltinView === 'schedule'" class="zone-block">
      <div class="zone-contributors">
        <ContributorsPanel
          :contributors="schedulePageContributors"
          title="本页录入者"
          creator-badge-text="录入者"
          empty-text="当前页面暂无录入者"
        />
      </div>
      <section class="schedule-filter-card">
        <div class="schedule-filter-row">
          <label class="schedule-filter-field schedule-filter-field--search">
            <Search :size="17" />
            <UInput variant="none"
              v-model.trim="scheduleSearchKeyword"
              class="field-shell" :ui="{ base: 'schedule-search-input' }"
              type="text"
              aria-label="搜索赛事" placeholder="搜索比赛、地点、QQ群或公告" />
          </label>
          <div class="schedule-filter-actions">
            <UButton variant="ghost" color="neutral"
              v-if="hasActiveScheduleFilters"
              type="button"
              class="schedule-filter-btn"
              @click="resetScheduleFilters"
            >
              重置筛选
            </UButton>
            <UButton variant="ghost" color="neutral" type="button" class="schedule-filter-btn" :disabled="loadingSchedules" @click="loadSchedules">
              <RefreshCw :size="15" />{{ loadingSchedules ? "刷新中..." : "刷新" }}
            </UButton>
            <UButton
              v-if="canSubmitCompetition"
              type="button"
              class="btn btn-accent btn-sm"
              @click="toggleScheduleEditor"
            >
              {{ showScheduleEditor || editingScheduleId ? "收起表单" : canManageCompetition ? "＋ 新增锦标赛" : "＋ 提交锦标赛" }}
            </UButton>
          </div>
        </div>

        <div class="schedule-filter-groups">
          <div class="schedule-filter-group">
            <div class="schedule-filter-group-title">年份</div>
            <div class="schedule-filter-tag-list">
              <UButton variant="ghost" color="neutral"
                v-for="year in scheduleYears"
                :key="`year-${year}`"
                type="button"
                class="schedule-filter-tag schedule-filter-tag--year tabular-nums"
                :class="{ 'is-active': Number(year) === Number(activeScheduleYear) }"
                :aria-pressed="Number(year) === Number(activeScheduleYear)"
                @click="activeScheduleYear = Number(year)"
              >
                {{ year }}
              </UButton>
            </div>
          </div>

          <div class="schedule-filter-group">
            <div class="schedule-filter-group-title">比赛类型</div>
            <div class="schedule-filter-tag-list">
              <UButton variant="ghost" color="neutral"
                type="button"
                class="schedule-filter-tag schedule-filter-tag--category"
                :class="{ 'is-active': activeScheduleCategory === FILTER_ALL }"
                :aria-pressed="activeScheduleCategory === FILTER_ALL"
                @click="activeScheduleCategory = FILTER_ALL"
              >
                全部
              </UButton>
              <UButton variant="ghost" color="neutral"
                v-for="category in scheduleCategoryOptions"
                :key="`schedule-category-${category}`"
                type="button"
                class="schedule-filter-tag schedule-filter-tag--category"
                :class="{ 'is-active': activeScheduleCategory === category }"
                :aria-pressed="activeScheduleCategory === category"
                @click="activeScheduleCategory = category"
              >
                {{ category }}
              </UButton>
            </div>
          </div>

          <div class="schedule-filter-group">
            <div class="schedule-filter-group-title">地点</div>
            <div class="schedule-filter-tag-list">
              <UButton variant="ghost" color="neutral"
                type="button"
                class="schedule-filter-tag schedule-filter-tag--place"
                :class="{ 'is-active': activeScheduleLocation === FILTER_ALL }"
                :aria-pressed="activeScheduleLocation === FILTER_ALL"
                @click="activeScheduleLocation = FILTER_ALL"
              >
                全部
              </UButton>
              <UButton variant="ghost" color="neutral"
                v-for="location in scheduleLocationOptions"
                :key="`schedule-location-${location}`"
                type="button"
                class="schedule-filter-tag schedule-filter-tag--place"
                :class="{ 'is-active': activeScheduleLocation === location }"
                :aria-pressed="activeScheduleLocation === location"
                @click="activeScheduleLocation = location"
              >
                {{ location }}
              </UButton>
            </div>
          </div>

          <div class="schedule-filter-group">
            <div class="schedule-filter-group-title">状态</div>
            <div class="schedule-filter-tag-list">
              <UButton variant="ghost" color="neutral"
                type="button"
                class="schedule-filter-tag schedule-filter-tag--status"
                :class="{ 'is-active': activeScheduleStatus === FILTER_ALL }"
                :aria-pressed="activeScheduleStatus === FILTER_ALL"
                @click="activeScheduleStatus = FILTER_ALL"
              >
                全部
              </UButton>
              <UButton variant="ghost" color="neutral"
                type="button"
                class="schedule-filter-tag schedule-filter-tag--status"
                :class="{ 'is-active': activeScheduleStatus === 'upcoming' }"
                :aria-pressed="activeScheduleStatus === 'upcoming'"
                @click="activeScheduleStatus = 'upcoming'"
              >
                未结束
              </UButton>
              <UButton variant="ghost" color="neutral"
                type="button"
                class="schedule-filter-tag schedule-filter-tag--status"
                :class="{ 'is-active': activeScheduleStatus === 'past' }"
                :aria-pressed="activeScheduleStatus === 'past'"
                @click="activeScheduleStatus = 'past'"
              >
                已结束
              </UButton>
            </div>
          </div>
        </div>

        <p class="schedule-filter-result tabular-nums">{{ scheduleFilterSummary }}</p>
      </section>

      <Transition name="aw-collapse">
        <section v-if="canSubmitCompetition && (showScheduleEditor || editingScheduleId)" ref="scheduleEditorRef" class="editor-card">
          <div class="editor-card-head">
            <h2>{{ editingScheduleId ? "修改锦标赛" : canManageCompetition ? "新增锦标赛" : "提交锦标赛" }}</h2>
            <UButton variant="outline" color="neutral" size="sm" type="button" class="btn btn-mini" :disabled="savingSchedule" @click="closeScheduleEditor">收起</UButton>
          </div>
          <form class="editor-form" @submit.prevent="submitSchedule">
            <div class="form-grid form-grid--schedule">
              <label class="field-stack">
                <span class="field-label">开始日期 *</span>
                <UInput variant="none" v-model="scheduleForm.event_date" class="field-shell" :ui="{ base: 'input' }" type="date" required />
              </label>
              <label class="field-stack">
                <span class="field-label">结束日期</span>
                <UInput variant="none" v-model="scheduleForm.end_date" class="field-shell" :ui="{ base: 'input' }" type="date" />
              </label>
              <label class="field-stack">
                <span class="field-label">具体时段（选填）</span>
                <UInput variant="none" v-model.trim="scheduleForm.competition_time_range" class="field-shell" :ui="{ base: 'input' }" placeholder="例如 09:00-14:00" />
              </label>
              <label class="field-stack">
                <span class="field-label">比赛名称 *</span>
                <UInput variant="none" v-model.trim="scheduleForm.competition_type" class="field-shell" :ui="{ base: 'input' }" placeholder="例如 ICPC 沈阳站" required />
              </label>
              <label class="field-stack">
                <span class="field-label">举办地点 *</span>
                <UInput variant="none" v-model.trim="scheduleForm.location" class="field-shell" :ui="{ base: 'input' }" placeholder="城市或承办高校" required />
              </label>
              <label class="field-stack">
                <span class="field-label">QQ 群或链接</span>
                <UInput variant="none" v-model.trim="scheduleForm.qq_group" class="field-shell" :ui="{ base: 'input' }" placeholder="群号或 https://..." />
              </label>
              <label class="field-stack form-span">
                <span class="field-label">关联赛事公告</span>
                <FieldSelect v-model="scheduleForm.announcement" class="select"
                  :items="[{ label: '不关联公告', value: '' }, ...(noticeOptions).map(item => ({ label: (item.title), value: String(item.id) }))]" />
              </label>
            </div>
            <div class="action-row">
              <UButton type="submit" class="btn btn-accent" :disabled="savingSchedule">
                {{ savingSchedule ? "提交中..." : editingScheduleId ? "保存修改" : canManageCompetition ? "新增记录" : "提交审核" }}
              </UButton>
              <UButton variant="outline" color="neutral" v-if="editingScheduleId" type="button" class="btn" :disabled="savingSchedule" @click="closeScheduleEditor">
                取消修改
              </UButton>
            </div>
          </form>
        </section>
      </Transition>

      <SkeletonBlock v-if="loadingSchedules && !scheduleRows.length" :lines="5" :line-height="18" label="正在加载锦标赛列表" />
      <EmptyErrorState
        v-else-if="schedulesError && !scheduleRows.length"
        tone="error"
        title="锦标赛加载失败"
        :description="schedulesError"
        action-label="重新加载"
        :busy="loadingSchedules"
        @action="loadSchedules"
      />
      <EmptyErrorState
        v-else-if="!scheduleRows.length"
        title="当前年份暂无锦标赛"
        description="你可以切换其他年份查看，或提交新增赛程信息。"
      />
      <EmptyErrorState
        v-else-if="!filteredScheduleRows.length"
        title="当前筛选条件下暂无锦标赛"
        description="试试放宽类型、地点或状态筛选条件。"
        action-label="重置筛选"
        @action="resetScheduleFilters"
      />
      <div v-else class="schedule-table-wrap" :class="{ 'is-loading': loadingSchedules }">
        <table class="schedule-table">
          <colgroup>
            <col class="schedule-col-name" />
            <col class="schedule-col-tags" />
            <col class="schedule-col-period" />
            <col class="schedule-col-location" />
            <col class="schedule-col-contact" />
            <col class="schedule-col-notice" />
            <col v-if="canManageCompetition" class="schedule-col-actions" />
          </colgroup>
          <thead>
            <tr>
              <th>比赛名称</th>
              <th>比赛类型</th>
              <th>比赛时间</th>
              <th>地点</th>
              <th>QQ群或链接</th>
              <th>关联公告</th>
              <th v-if="canManageCompetition">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in filteredScheduleRows"
              :id="scheduleRowId(row)"
              :key="row.id"
              :class="{
                'schedule-row--muted': row.is_past,
                'schedule-row--focused': Number(row.id) === Number(focusedScheduleId),
              }"
            >
              <td class="schedule-table__title" :title="row.competition_type || ''">
                <span>{{ row.competition_type || "-" }}</span>
                <small>{{ row.is_past ? "已结束" : "未结束" }}</small>
              </td>
              <td>
                <div class="schedule-tags">
                  <span
                    v-for="tag in getScheduleTags(row)"
                    :key="`${row.id}-${tag.label}`"
                    class="schedule-tag"
                    :class="`schedule-tag--${tag.type}`"
                  >
                    {{ tag.label }}
                  </span>
                </div>
              </td>
              <td>
                <div class="schedule-period tabular-nums">
                  <strong>{{ formatDateRange(row.event_date, row.end_date) }}</strong>
                  <span>{{ row.competition_time_range || "时间待补充" }}</span>
                </div>
              </td>
              <td data-label="地点" class="schedule-cell-ellipsis" :title="row.location || ''">{{ row.location || "-" }}</td>
              <td data-label="联系">
                <a
                  v-if="getScheduleContactHref(row.qq_group)"
                  class="schedule-link-pill"
                  :href="getScheduleContactHref(row.qq_group)"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  打开链接
                </a>
                <span v-else class="schedule-cell-ellipsis" :title="row.qq_group || ''">{{ row.qq_group || "-" }}</span>
              </td>
              <td data-label="公告">
                <UButton variant="ghost" color="neutral" v-if="row.announcement" type="button" class="schedule-link-pill schedule-link-pill--notice" @click="openNoticeFromSchedule(row)">
                  {{ row.announcement_title || "查看公告" }}
                </UButton>
                <span v-else class="meta">-</span>
              </td>
              <td v-if="canManageCompetition">
                <div class="table-actions">
                  <UButton variant="outline" color="neutral" size="sm" type="button" class="btn btn-mini" :disabled="removingScheduleId === row.id" @click="startEditSchedule(row)">编辑</UButton>
                  <UButton color="error" size="sm" type="button" class="btn btn-mini btn-danger" :disabled="removingScheduleId === row.id" @click="removeSchedule(row)">
                    {{ removingScheduleId === row.id ? "删除中..." : "删除" }}
                  </UButton>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-else-if="activeBuiltinView === 'notice'" class="zone-block">
      <div class="zone-contributors">
        <ContributorsPanel
          :contributors="noticePageContributors"
          title="本页录入者"
          creator-badge-text="录入者"
          empty-text="当前页面暂无录入者"
        />
      </div>

      <div class="notice-layout">
        <aside class="notice-filter">
          <h3>赛事筛选</h3>
          <div class="notice-filter-tree">
            <section
              v-for="item in noticeFilters"
              :key="item.key"
              class="notice-filter-group"
              :class="{ 'notice-filter-group--active': item.key === activeSeries }"
            >
              <UButton variant="ghost" color="neutral" type="button" class="notice-filter-series" :aria-pressed="item.key === activeSeries" @click="setNoticeSeries(item.key)">
                <span>{{ item.name }}</span>
                <small v-if="item.count">共 {{ item.count }} 条</small>
              </UButton>
              <div v-if="item.key !== FILTER_ALL && item.key === activeSeries" class="notice-filter-children">
                <div class="notice-filter-row">
                  <label class="filter-label">年份</label>
                  <div class="chips chips--nested">
                    <UButton variant="outline" color="neutral" size="sm"
                      type="button"
                      class="btn btn-mini"
                      :class="{ 'btn-accent': String(activeNoticeYear) === String(FILTER_ALL) }"
                      @click="activeNoticeYear = FILTER_ALL"
                    >
                      全部
                    </UButton>
                    <UButton variant="outline" color="neutral" size="sm"
                      v-for="year in seriesYears"
                      :key="`notice-year-${item.key}-${year}`"
                      type="button"
                      class="btn btn-mini"
                      :class="{ 'btn-accent': String(year) === String(activeNoticeYear) }"
                      @click="activeNoticeYear = year"
                    >
                      {{ year }}
                    </UButton>
                  </div>
                </div>
                <div class="notice-filter-row">
                  <label class="filter-label">阶段</label>
                  <div class="chips chips--nested">
                    <UButton variant="outline" color="neutral" size="sm"
                      type="button"
                      class="btn btn-mini"
                      :class="{ 'btn-accent': activeStage === FILTER_ALL }"
                      @click="activeStage = FILTER_ALL"
                    >
                      全部
                    </UButton>
                    <UButton variant="outline" color="neutral" size="sm"
                      v-for="stage in stageOptions"
                      :key="`${item.key}-${stage.key}`"
                      type="button"
                      class="btn btn-mini"
                      :class="{ 'btn-accent': stage.key === activeStage }"
                      @click="activeStage = stage.key"
                    >
                      {{ stage.name }}
                    </UButton>
                  </div>
                </div>
              </div>
            </section>
          </div>
        </aside>

        <div ref="noticeMainRef" class="notice-main">
        <Transition name="aw-collapse">
          <section v-if="canSubmitCompetition && (showNoticeEditor || editingNoticeId)" ref="noticeEditorRef" class="editor-card">
            <div class="editor-card-head">
              <h2>{{ editingNoticeId ? "修改赛事公告" : canManageCompetition ? "发布赛事公告" : "提交赛事公告" }}</h2>
              <UButton variant="outline" color="neutral" size="sm" type="button" class="btn btn-mini" :disabled="savingNotice" @click="closeNoticeEditor">收起</UButton>
            </div>
            <form class="editor-form" @submit.prevent="submitNotice">
              <div class="form-grid form-grid--notice">
                <FieldSelect v-model="noticeForm.series" class="select" @change="normalizeNoticeForm"
                  :items="[...(seriesOptions).map(item => ({ label: (item.name), value: item.key }))]" />
                <UInput variant="none"
                  v-model.number="noticeForm.year"
                  class="field-shell" :ui="{ base: 'input' }"
                  type="number"
                  min="2000"
                  max="2099"
                  placeholder="年份" />
                <FieldSelect v-model="noticeForm.stage" class="select"
                  :items="[...(formStageOptions).map(item => ({ label: (item.name), value: item.key }))]" />
                <UInput variant="none" v-model.trim="noticeForm.title" class="field-shell" :ui="{ base: 'input form-span' }" placeholder="公告标题" required />
              </div>
              <UTextarea variant="none" v-model="noticeForm.content_md" class="field-shell" :ui="{ base: 'textarea notice-textarea' }" :rows="18" placeholder="Markdown 公告内容" required />
              <label v-if="canManageCompetition" class="switch-line">
                <UCheckbox v-model="noticeForm.is_visible" />
                <span>对外显示</span>
              </label>
              <div class="action-row">
                <UButton type="submit" class="btn btn-accent" :disabled="savingNotice">
                  {{ noticeSubmitButtonText }}
                </UButton>
                <UButton variant="outline" color="neutral" v-if="editingNoticeId" type="button" class="btn" :disabled="savingNotice" @click="closeNoticeEditor">
                  取消修改
                </UButton>
              </div>
            </form>
          </section>
        </Transition>

        <div class="list-card">
          <div class="toolbar">
            <h2>公告列表</h2>
            <div class="action-row">
              <UButton
                v-if="canSubmitCompetition"
                type="button"
                class="btn btn-accent btn-sm"
                @click="toggleNoticeEditor"
              >
                {{ showNoticeEditor || editingNoticeId ? "收起发布" : canManageCompetition ? "＋ 发布公告" : "＋ 投稿公告" }}
              </UButton>
              <UButton variant="outline" color="neutral" type="button" class="btn btn-sm" :disabled="loadingNotices" @click="loadNotices">
                {{ loadingNotices ? "刷新中..." : "刷新" }}
              </UButton>
            </div>
          </div>
          <SkeletonBlock v-if="loadingNotices && !noticeRows.length" :lines="4" :line-height="18" label="正在加载赛事公告" />
          <EmptyErrorState
            v-else-if="noticesError && !noticeRows.length"
            tone="error"
            title="赛事公告加载失败"
            :description="noticesError"
            action-label="重新加载"
            :busy="loadingNotices"
            @action="loadNotices"
          />
          <EmptyErrorState
            v-else-if="!noticeRows.length"
            title="当前筛选条件下暂无公告"
            description="可以切换左侧赛事体系、年份或阶段查看历史归档。"
          />
          <div v-else class="notice-list" :class="{ 'is-loading': loadingNotices }">
            <article
              v-for="item in noticeRows"
              :key="item.id"
              class="notice-row"
              :class="{ 'notice-row--active': item.id === activeNoticeId }"
            >
              <div class="notice-row-head">
                <UButton variant="ghost" color="neutral" type="button" class="notice-main-btn" :aria-expanded="activeNoticeId === item.id" @click="openNoticeDetail(item.id)">
                  <strong>{{ item.title }}</strong>
                  <ChevronDown :size="17" />
                  <span class="meta tabular-nums">{{ seriesText(item.series) }} · {{ stageText(item.stage) }} · {{ formatDateTime(item.published_at || item.created_at) }}</span>
                </UButton>
                <div v-if="canEditNotice(item) || canManageCompetition" class="table-actions">
                  <UButton variant="outline" color="neutral" size="sm"
                    v-if="canEditNotice(item)"
                    type="button"
                    class="btn btn-mini"
                    :disabled="removingNoticeId === item.id"
                    @click="startEditNotice(item)"
                  >
                    编辑
                  </UButton>
                  <UButton color="error" size="sm" v-if="canManageCompetition" type="button" class="btn btn-mini btn-danger" :disabled="removingNoticeId === item.id" @click="removeNotice(item)">
                    {{ removingNoticeId === item.id ? "删除中..." : "删除" }}
                  </UButton>
                </div>
              </div>
              <Transition name="aw-collapse">
                <section v-if="activeNoticeId === item.id" class="notice-detail-inline">
                  <section class="markdown" v-html="noticeBody(item)"></section>
                </section>
              </Transition>
            </article>
          </div>
        </div>
        </div>
      </div>
    </section>

    <CompetitionPracticePanel v-else-if="activeBuiltinView === 'practice'" />
    <CompetitionCalendarPage v-else-if="activeBuiltinView === 'calendar'" />
    <ExtraPage v-else-if="activeBuiltinView === 'tricks'" slug="tricks" />
    <ExtraPage v-else-if="activeCustomPageSlug" :slug="activeCustomPageSlug" />
    <div v-else class="meta">当前分区暂未配置内容。</div>
  </section>
</template>

<script setup>
import CompetitionTabs from "../components/CompetitionTabs.vue";
import { ChevronDown, RefreshCw, Search } from "@lucide/vue";
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import CompetitionPracticePanel from "../components/CompetitionPracticePanel.vue";
import ContributorsPanel from "../components/ContributorsPanel.vue";
import EmptyErrorState from "../components/EmptyErrorState.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { useMarkdownCodeCopy } from "../composables/useMarkdownCodeCopy";
import { useRequestControllers } from "../composables/useRequestControllers";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";
import api, { isRequestCanceled } from "../services/api";
import { renderMarkdown } from "../services/markdown";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { aggregateCreatorContributors } from "../utils/contributors";
import { extractApiError } from "../utils/format";
import { safeScrollIntoView } from "../utils/motion";
import { sortScheduleRows } from "../utils/scheduleSort";
import { sanitizeHref } from "../utils/url";
import CompetitionCalendarPage from "./CompetitionCalendarPage.vue";
import ExtraPage from "./ExtraPage.vue";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const ui = useUiStore();
const requests = useRequestControllers();
const { competitionZoneNav, loadCompetitionZoneNav } = useCompetitionZoneNav();

const FALLBACK_ZONE_SECTIONS = [
  { key: "calendar", title: "常规赛", target_type: "builtin", builtin_view: "calendar", page_slug: "" },
  { key: "tricks", title: "trick技巧", target_type: "builtin", builtin_view: "tricks", page_slug: "" },
  { key: "schedule", title: "锦标赛", target_type: "builtin", builtin_view: "schedule", page_slug: "" },
  { key: "notice", title: "赛事公告", target_type: "builtin", builtin_view: "notice", page_slug: "" },
];

const FILTER_ALL = "all";
const SERIES_LABELS = { icpc: "ICPC", ccpc: "CCPC", lanqiao: "蓝桥杯", tianti: "天梯赛" };
const STAGE_LABELS = {
  all: "全部",
  general: "通用",
  regional: "区域赛",
  invitational: "邀请赛",
  provincial: "省赛",
  network: "网络赛",
  national: "国赛",
  popular: "普及赛",
  standard: "标准赛",
};
const SERIES_STAGE_KEYS = {
  icpc: ["network", "regional", "provincial", "invitational"],
  ccpc: ["network", "regional", "provincial", "invitational"],
  lanqiao: ["national", "provincial"],
  tianti: ["popular", "standard"],
};
const DEFAULT_NOTICE_SERIES = Object.entries(SERIES_LABELS).map(([key, name]) => ({
  key,
  name,
  count: 0,
  years: [new Date().getFullYear()],
  stages: (SERIES_STAGE_KEYS[key] || []).map((stageKey) => ({
    key: stageKey,
    name: STAGE_LABELS[stageKey] || stageKey,
    count: 0,
  })),
}));

const resolvedZoneSections = computed(() => (competitionZoneNav.value.length ? competitionZoneNav.value : FALLBACK_ZONE_SECTIONS));
const activeTab = ref(normalizeZoneTab(route.query.tab));
const canManageCompetition = computed(() => auth.isSchoolOrHigher);
const canSubmitCompetition = computed(() => auth.isAuthenticated);
const activeSection = computed(() => resolvedZoneSections.value.find((item) => item.key === activeTab.value) || resolvedZoneSections.value[0] || null);
const activeBuiltinView = computed(() => (activeSection.value?.target_type === "builtin" ? String(activeSection.value.builtin_view || "").trim() : ""));
const activeCustomPageSlug = computed(() => (activeSection.value?.target_type === "page" ? String(activeSection.value.page_slug || "").trim() : ""));
const activeSectionDescription = computed(() => {
  const mapping = {
    calendar: "集中查看近期常规线上赛程安排。",
    tricks: "整理赛时技巧、经验与踩坑记录。",
    schedule: "维护锦标赛与对应公告入口。",
    notice: "发布并归档各类赛事公告。",
    practice: "整理补题链接与练习入口。",
  };
  return mapping[activeBuiltinView.value] || "当前分区为管理员可配置的自定义页面。";
});
const activeSectionDescriptionHtml = computed(() => {
  if (activeBuiltinView.value === "tricks") {
    return renderMarkdown(
      "投稿前请阅读 [Trick 规范手册](/extra/about?doc=trick-guide) 和 [贡献值与投票规则](/extra/about?doc=trick-regulation)。",
    );
  }
  if (activeBuiltinView.value === "notice") {
    return renderMarkdown(
      "按赛事、年份和阶段查找通知。发布前请阅读 [赛事公告规范手册](/extra/about?doc=announcement-guide)。",
    );
  }
  if (activeBuiltinView.value === "schedule") {
    return renderMarkdown("更多赛事群聊和榜单见 [ACMer.info](https://acmer.info/)。");
  }
  return renderMarkdown(activeSectionDescription.value || "");
});

const scheduleYears = ref([new Date().getFullYear()]);
const activeScheduleYear = ref(new Date().getFullYear());
const scheduleRows = ref([]);
const allScheduleRows = ref([]);
const noticeOptions = ref([]);
const loadingSchedules = ref(false);
const schedulesError = ref("");
const savingSchedule = ref(false);
const removingScheduleId = ref(null);
const showScheduleEditor = ref(false);
const scheduleInitialized = ref(false);
const editingScheduleId = ref(null);
const focusedScheduleId = ref(null);
const scheduleEditorRef = ref(null);
const initialScheduleAnnouncementId = ref(null);
const scheduleForm = reactive({ event_date: "", end_date: "", competition_time_range: "", competition_type: "", location: "", qq_group: "", announcement: "" });
const scheduleSearchKeyword = ref("");
const activeScheduleCategory = ref(FILTER_ALL);
const activeScheduleLocation = ref(FILTER_ALL);
const activeScheduleStatus = ref(FILTER_ALL);
const hasActiveScheduleFilters = computed(() =>
  Boolean(
    scheduleSearchKeyword.value.trim() ||
      activeScheduleCategory.value !== FILTER_ALL ||
      activeScheduleLocation.value !== FILTER_ALL ||
      activeScheduleStatus.value !== FILTER_ALL,
  ),
);

const seriesOptions = ref([]);
const noticeFilters = computed(() => [
  { key: FILTER_ALL, name: "全部赛事", count: seriesOptions.value.reduce((total, item) => total + Number(item.count || 0), 0) },
  ...seriesOptions.value,
]);
const activeSeries = ref(FILTER_ALL);
const activeNoticeYear = ref(FILTER_ALL);
const activeStage = ref(FILTER_ALL);
const noticeRows = ref([]);
const activeNoticeId = ref(null);
const pendingNoticeId = ref(null);
const loadingNotices = ref(false);
const noticesError = ref("");
const savingNotice = ref(false);
const removingNoticeId = ref(null);
const showNoticeEditor = ref(false);
const noticeInitialized = ref(false);
const editingNoticeId = ref(null);
const noticeEditorRef = ref(null);
const noticeMainRef = ref(null);

useMarkdownCodeCopy(noticeMainRef, () => [activeNoticeId.value, noticeRows.value]);
const NOTICE_CONTENT_TEMPLATE = `比赛名称：XXXX年 [ICPC/CCPC] XX[省/市] [区域赛/邀请赛/省赛/邀请赛暨省赛]

比赛时间：XXXX 年 XX 月 XX 日

承办方学校：XXXX[大学/学院]

邀请函链接：推荐使用markdown语法：\`[比赛名称 邀请函](邀请函链接)\`

出题组：未说明可填\`无\`

是否有中文：[是/否]

是否有外榜：[是/否]，如果有的话可以附上外榜链接

比赛场地：[机房/体育馆/线上]

午饭：XXXX

热身赛与正式赛是否在同一天：[是/否]

周边推荐旅游场所：XXXX

其他特殊说明：`;
const noticeForm = reactive({ title: "", content_md: NOTICE_CONTENT_TEMPLATE, series: "icpc", year: new Date().getFullYear(), stage: "regional", is_visible: true });

const activeNotice = computed(() => noticeRows.value.find((item) => item.id === activeNoticeId.value) || null);
const noticeSubmitButtonText = computed(() => {
  if (savingNotice.value) return "提交中...";
  if (editingNoticeId.value) {
    return canManageCompetition.value ? "保存修改" : "提交审核";
  }
  return canManageCompetition.value ? "发布公告" : "提交审核";
});
const schedulePageContributors = computed(() =>
  aggregateCreatorContributors(allScheduleRows.value, { userKey: "created_by" }),
);
const scheduleCategoryOptions = computed(() => {
  const categories = new Set();
  for (const row of scheduleRows.value) {
    for (const category of inferScheduleCategories(row)) categories.add(category);
  }
  return [...categories].sort((a, b) => a.localeCompare(b, "zh-CN"));
});
const scheduleLocationOptions = computed(() => {
  const locations = new Set(
    scheduleRows.value
      .map((row) => String(row.location || "").trim())
      .filter(Boolean),
  );
  return [...locations].sort((a, b) => a.localeCompare(b, "zh-CN")).slice(0, 24);
});
const filteredScheduleRows = computed(() => {
  const keyword = scheduleSearchKeyword.value.trim().toLowerCase();
  const filtered = scheduleRows.value.filter((row) => {
    const searchableText = [
      row.competition_type,
      row.location,
      row.qq_group,
      row.announcement_title,
      row.competition_time_range,
      formatDateRange(row.event_date, row.end_date),
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    if (keyword && !searchableText.includes(keyword)) return false;
    if (activeScheduleCategory.value !== FILTER_ALL && !inferScheduleCategories(row).includes(activeScheduleCategory.value)) return false;
    if (activeScheduleLocation.value !== FILTER_ALL && String(row.location || "").trim() !== activeScheduleLocation.value) return false;
    if (activeScheduleStatus.value === "past" && !row.is_past) return false;
    if (activeScheduleStatus.value === "upcoming" && row.is_past) return false;
    return true;
  });
  return sortScheduleRows(filtered);
});
const scheduleFilterSummary = computed(() => {
  const selected = [];
  if (scheduleSearchKeyword.value.trim()) selected.push(`关键词：${scheduleSearchKeyword.value.trim()}`);
  if (activeScheduleCategory.value !== FILTER_ALL) selected.push(`类型：${activeScheduleCategory.value}`);
  if (activeScheduleLocation.value !== FILTER_ALL) selected.push(`地点：${activeScheduleLocation.value}`);
  if (activeScheduleStatus.value !== FILTER_ALL) selected.push(`状态：${activeScheduleStatus.value === "past" ? "已结束" : "未结束"}`);
  const suffix = selected.length ? `，${selected.join("，")}` : "";
  return `共 ${scheduleRows.value.length} 场锦标赛，当前显示 ${filteredScheduleRows.value.length} 场${suffix}`;
});
const noticePageContributors = computed(() =>
  aggregateCreatorContributors(noticeOptions.value, {
    userKey: "created_by",
    getTime: (item) => item?.published_at || item?.created_at || null,
  }),
);
const activeSeriesOption = computed(() => seriesOptions.value.find((item) => item.key === activeSeries.value) || null);
const needsYearStage = computed(() => activeSeries.value !== FILTER_ALL);
const seriesYears = computed(() => {
  const years = (activeSeriesOption.value?.years || []).map(Number).filter(Number.isFinite);
  const sorted = [...new Set(years)].sort((a, b) => b - a);
  return sorted.length ? sorted : [new Date().getFullYear()];
});
const stageOptions = computed(() => activeSeriesOption.value?.stages || []);
const formStageOptions = computed(() => getStageOptionsBySeries(noticeForm.series));

function normalizeZoneTab(value) {
  const key = String(value || "").trim();
  return resolvedZoneSections.value.some((item) => item.key === key) ? key : resolvedZoneSections.value[0]?.key || "calendar";
}
function normalizePositiveId(value) {
  const normalized = Number.parseInt(String(value || "").trim(), 10);
  return Number.isInteger(normalized) && normalized > 0 ? normalized : null;
}
function findSectionKeyByBuiltinView(builtinView, fallbackKey = "calendar") {
  return resolvedZoneSections.value.find((item) => item.target_type === "builtin" && item.builtin_view === builtinView)?.key || fallbackKey;
}
function syncZoneTabToRoute(tab) {
  const normalized = normalizeZoneTab(tab);
  const nextQuery = { ...route.query, tab: normalized };
  if (normalized !== findSectionKeyByBuiltinView("notice", "notice")) delete nextQuery.notice;
  delete nextQuery.question;
  if (
    String(route.query.tab || "").trim() === String(nextQuery.tab || "").trim() &&
    String(route.query.notice || "").trim() === String(nextQuery.notice || "").trim()
  ) {
    return;
  }
  router.replace({ name: "competitions", query: nextQuery }).catch(() => {});
}
function syncNoticeQuery(noticeId) {
  const normalizedId = normalizePositiveId(noticeId);
  const nextQuery = { ...route.query, tab: findSectionKeyByBuiltinView("notice", "notice") };
  if (normalizedId) nextQuery.notice = String(normalizedId);
  else delete nextQuery.notice;
  delete nextQuery.question;
  if (
    String(route.query.tab || "").trim() === String(nextQuery.tab || "").trim() &&
    String(route.query.notice || "").trim() === String(nextQuery.notice || "").trim()
  ) {
    return;
  }
  router.replace({ name: "competitions", query: nextQuery }).catch(() => {});
}
function getErrorText(error, fallback = "操作失败") {
  const payload = error?.response?.data;
  if (!payload) return fallback;
  if (typeof payload === "string") return payload;
  if (typeof payload?.detail === "string") return payload.detail;
  return fallback;
}
function extractRows(data) {
  if (Array.isArray(data)) return data;
  return Array.isArray(data?.results) ? data.results : [];
}
function nextPageFromUrl(url) {
  if (!url) return null;
  try {
    const parsed = new URL(url, window.location.origin);
    const page = Number(parsed.searchParams.get("page"));
    return Number.isFinite(page) && page > 0 ? page : null;
  } catch {
    return null;
  }
}
async function fetchAll(path, params = {}, signal) {
  const rows = [];
  let page = 1;
  while (page) {
    const { data } = await api.get(path, { params: { ...params, page }, signal });
    rows.push(...extractRows(data));
    page = Array.isArray(data) ? null : nextPageFromUrl(data?.next);
  }
  return rows;
}
function formatDate(value) {
  if (!value) return "-";
  return String(value).slice(0, 10);
}
function formatDateRange(startValue, endValue) {
  const start = formatDate(startValue);
  const end = formatDate(endValue || startValue);
  if (start === end) return start;
  return `${start} - ${end}`;
}
function inferScheduleCategories(row) {
  const text = `${row?.competition_type || ""} ${row?.announcement_title || ""}`.toLowerCase();
  const rules = [
    ["ICPC", /\bicpc\b/i],
    ["CCPC", /\bccpc\b/i],
    ["蓝桥杯", /蓝桥杯/],
    ["天梯赛", /天梯赛/],
    ["区域赛", /区域赛/],
    ["邀请赛", /邀请赛/],
    ["省赛", /省赛/],
    ["国赛", /国赛|全国/],
    ["网络赛", /网络赛/],
  ];
  return rules.filter(([, pattern]) => pattern.test(text)).map(([label]) => label);
}
function getScheduleTags(row) {
  const tags = [];
  for (const category of inferScheduleCategories(row)) tags.push({ label: category, type: "category" });
  return tags;
}
function getScheduleContactHref(value) {
  const raw = String(value || "").trim();
  if (!raw) return "";
  if (/^https?:\/\//i.test(raw)) return sanitizeHref(raw, { allowRelative: false });
  if (/^www\./i.test(raw)) return sanitizeHref(`https://${raw}`, { allowRelative: false });
  return "";
}
function formatDateTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")} ${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
}
function getStageOptionsBySeries(series) {
  return (SERIES_STAGE_KEYS[String(series || "").trim()] || []).map((stageKey) => ({
    key: stageKey,
    name: STAGE_LABELS[stageKey] || stageKey,
  }));
}
function normalizeSeriesTaxonomyItem(item) {
  const seriesKey = String(item?.key || "").trim();
  const defaultItem = DEFAULT_NOTICE_SERIES.find((entry) => entry.key === seriesKey);
  const years = [...new Set((item?.years || defaultItem?.years || []).map(Number).filter(Number.isFinite))].sort((a, b) => b - a);
  return {
    ...(defaultItem || {}),
    ...item,
    key: seriesKey,
    name: SERIES_LABELS[seriesKey] || item?.name || seriesKey,
    years: years.length ? years : [...(defaultItem?.years || [new Date().getFullYear()])],
    stages: getStageOptionsBySeries(seriesKey).map((stageItem) => {
      const matched = Array.isArray(item?.stages) ? item.stages.find((entry) => entry?.key === stageItem.key) : null;
      return { ...stageItem, count: Number(matched?.count || 0) };
    }),
    count: Number(item?.count || 0),
  };
}
function isSeriesWithYear(series) { return Object.prototype.hasOwnProperty.call(SERIES_LABELS, String(series || "").trim()); }
function normalizeStageValue(stage) { return stage || "general"; }
function stageText(stage) { return STAGE_LABELS[normalizeStageValue(stage)] || stage || "-"; }
function seriesText(series) { return SERIES_LABELS[series] || series || "-"; }
function normalizeDateInputValue(value) { return value ? String(value).slice(0, 10) : ""; }
function setNoticeSeries(seriesKey) {
  activeSeries.value = seriesKey;
}
function resetScheduleFilters() {
  scheduleSearchKeyword.value = "";
  activeScheduleCategory.value = FILTER_ALL;
  activeScheduleLocation.value = FILTER_ALL;
  activeScheduleStatus.value = FILTER_ALL;
}

function scheduleRowId(row) {
  return row?.id ? `schedule-row-${row.id}` : undefined;
}

async function applyRouteScheduleQuery(rawScheduleId) {
  const scheduleId = normalizePositiveId(rawScheduleId);
  focusedScheduleId.value = scheduleId;
  if (!scheduleId) return;

  const existing = allScheduleRows.value.find((item) => Number(item.id) === scheduleId)
    || scheduleRows.value.find((item) => Number(item.id) === scheduleId);
  let target = existing || null;
  if (!target) {
    try {
      const { data } = await api.get(`/competition-schedules/${scheduleId}/`);
      target = data?.id ? data : null;
    } catch {
      target = null;
    }
  }
  if (!target) return;

  const year = Number(String(target.event_date || "").slice(0, 4));
  if (Number.isFinite(year)) {
    activeScheduleYear.value = year;
  }
  if (activeBuiltinView.value === "schedule") {
    await loadSchedules();
    await nextTick();
    safeScrollIntoView(document.getElementById(scheduleRowId(target)), {
      behavior: "smooth",
      block: "center",
    });
  }
}

function toggleScheduleEditor() {
  if (showScheduleEditor.value || editingScheduleId.value) {
    closeScheduleEditor();
    return;
  }
  showScheduleEditor.value = true;
}

function closeScheduleEditor() {
  resetScheduleForm();
  showScheduleEditor.value = false;
}

function resetScheduleForm() {
  editingScheduleId.value = null;
  initialScheduleAnnouncementId.value = null;
  scheduleForm.event_date = "";
  scheduleForm.end_date = "";
  scheduleForm.competition_time_range = "";
  scheduleForm.competition_type = "";
  scheduleForm.location = "";
  scheduleForm.qq_group = "";
  scheduleForm.announcement = "";
}
async function loadScheduleYears() {
  const controller = requests.replace("schedule-years");
  try {
    const rows = await fetchAll("/competition-schedules/", {}, controller.signal);
    if (!requests.isCurrent("schedule-years", controller)) return;
    allScheduleRows.value = rows;
    const years = rows.map((item) => Number(String(item.event_date || "").slice(0, 4))).filter(Number.isFinite);
    scheduleYears.value = [...new Set(years)].sort((a, b) => b - a);
    if (!scheduleYears.value.length) scheduleYears.value = [new Date().getFullYear()];
    if (!scheduleYears.value.includes(Number(activeScheduleYear.value))) activeScheduleYear.value = scheduleYears.value[0];
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("schedule-years", controller)) return;
    allScheduleRows.value = [];
    throw error;
  } finally {
    requests.release("schedule-years", controller);
  }
}
async function loadSchedules() {
  const controller = requests.replace("schedules");
  loadingSchedules.value = true;
  schedulesError.value = "";
  try {
    const nextRows = await fetchAll("/competition-schedules/", { year: Number(activeScheduleYear.value) }, controller.signal);
    if (!requests.isCurrent("schedules", controller)) return;
    scheduleRows.value = nextRows;
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("schedules", controller)) return;
    const msg = extractApiError(error, "锦标赛加载失败");
    schedulesError.value = msg;
    if (!scheduleRows.value.length) {
      ui.error(msg);
    }
  } finally {
    if (requests.release("schedules", controller)) {
      loadingSchedules.value = false;
    }
  }
}

function startEditSchedule(row) {
  editingScheduleId.value = row.id;
  showScheduleEditor.value = true;
  initialScheduleAnnouncementId.value = row.announcement ? Number(row.announcement) : null;
  scheduleForm.event_date = normalizeDateInputValue(row.event_date);
  scheduleForm.end_date = normalizeDateInputValue(row.end_date || row.event_date);
  scheduleForm.competition_time_range = row.competition_time_range || "";
  scheduleForm.competition_type = row.competition_type || "";
  scheduleForm.location = row.location || "";
  scheduleForm.qq_group = row.qq_group || "";
  scheduleForm.announcement = row.announcement ? String(row.announcement) : "";
  nextTick(() => safeScrollIntoView(scheduleEditorRef.value, { behavior: "smooth", block: "start" }));
}
async function submitSchedule() {
  if (!canSubmitCompetition.value) return;
  const eventDate = normalizeDateInputValue(scheduleForm.event_date);
  const endDate = normalizeDateInputValue(scheduleForm.end_date || scheduleForm.event_date);
  if (!eventDate || !String(scheduleForm.competition_type || "").trim() || !String(scheduleForm.location || "").trim()) {
    ui.info("请完整填写日期、比赛名称和地点。");
    return;
  }
  if (endDate && endDate < eventDate) {
    ui.info("结束日期不能早于开始日期");
    return;
  }
  const payload = {
    event_date: eventDate,
    end_date: endDate || eventDate,
    competition_time_range: String(scheduleForm.competition_time_range || "").trim(),
    competition_type: String(scheduleForm.competition_type || "").trim(),
    location: String(scheduleForm.location || "").trim(),
    qq_group: String(scheduleForm.qq_group || "").trim(),
    announcement: scheduleForm.announcement ? Number(scheduleForm.announcement) : null,
  };
  savingSchedule.value = true;
  try {
    if (editingScheduleId.value) await api.patch(`/competition-schedules/${editingScheduleId.value}/`, payload);
    else {
      const { data } = await api.post("/competition-schedules/", payload);
      ui.success(data?.status === "pending" ? "锦标赛已提交，等待管理员审核" : "锦标赛已新增");
    }
    if (editingScheduleId.value) ui.success("锦标赛已更新");
    closeScheduleEditor();
    await Promise.all([loadScheduleYears(), loadSchedules()]);
  } catch (error) {
    ui.error(extractApiError(error, "锦标赛提交失败"));
  } finally {
    savingSchedule.value = false;
  }
}

async function removeSchedule(row) {
  if (!canManageCompetition.value || removingScheduleId.value === row.id) return;
  const confirmed = await ui.confirm({
    title: "删除锦标赛记录",
    message: `确认删除“${row.competition_type || "该锦标赛"}”吗？此操作不可撤销。`,
    confirmText: "确认删除",
    cancelText: "保留",
    tone: "danger",
  });
  if (!confirmed) return;

  removingScheduleId.value = row.id;
  try {
    await api.delete(`/competition-schedules/${row.id}/`);
    ui.success("赛事记录已删除");
    if (editingScheduleId.value === row.id) closeScheduleEditor();
    await Promise.all([loadScheduleYears(), loadSchedules()]);
  } catch (error) {
    ui.error(extractApiError(error, "赛事记录删除失败"));
  } finally {
    removingScheduleId.value = null;
  }
}
async function loadNoticeTaxonomy() {
  const controller = requests.replace("notice-taxonomy");
  try {
    const { data } = await api.get("/competition-notices/taxonomy/", {
      signal: controller.signal,
    });
    if (!requests.isCurrent("notice-taxonomy", controller)) return;
    const incoming = Array.isArray(data?.series) ? data.series : [];
    const incomingMap = new Map(incoming.map((item) => [String(item?.key || "").trim(), item]));
    seriesOptions.value = DEFAULT_NOTICE_SERIES.map((defaultItem) => normalizeSeriesTaxonomyItem(incomingMap.get(defaultItem.key) || defaultItem));
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("notice-taxonomy", controller)) return;
    throw error;
  } finally {
    requests.release("notice-taxonomy", controller);
  }
}
function normalizeNoticeForm() {
  if (!Number.isFinite(Number(noticeForm.year))) {
    noticeForm.year = new Date().getFullYear();
  }
  const validStageOptions = getStageOptionsBySeries(noticeForm.series);
  if (!validStageOptions.some((item) => item.key === noticeForm.stage)) {
    noticeForm.stage = validStageOptions[0]?.key || "general";
  }
}
function normalizeNoticeFilter() {
  if (!needsYearStage.value) {
    activeNoticeYear.value = FILTER_ALL;
    activeStage.value = FILTER_ALL;
    return;
  }
  if (activeNoticeYear.value !== FILTER_ALL && !seriesYears.value.map(String).includes(String(activeNoticeYear.value))) activeNoticeYear.value = FILTER_ALL;
  if (!stageOptions.value.some((item) => item.key === activeStage.value)) activeStage.value = FILTER_ALL;
}
async function loadNoticeOptions() {
  if (!canSubmitCompetition.value) return;
  const controller = requests.replace("notice-options");
  try {
    const nextOptions = await fetchAll(
      "/competition-notices/",
      { include_hidden: canManageCompetition.value ? 1 : 0, order: "oldest" },
      controller.signal,
    );
    if (!requests.isCurrent("notice-options", controller)) return;
    noticeOptions.value = nextOptions;
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("notice-options", controller)) return;
    noticeOptions.value = [];
  } finally {
    requests.release("notice-options", controller);
  }
}
async function loadNotices() {
  const controller = requests.replace("notices");
  loadingNotices.value = true;
  noticesError.value = "";
  try {
    const params = { include_hidden: canManageCompetition.value ? 1 : 0 };
    if (activeSeries.value !== FILTER_ALL) params.series = activeSeries.value;
    if (needsYearStage.value && activeNoticeYear.value !== FILTER_ALL) params.year = Number(activeNoticeYear.value);
    if (activeStage.value && activeStage.value !== FILTER_ALL) params.stage = activeStage.value;
    const nextRows = await fetchAll("/competition-notices/", params, controller.signal);
    if (!requests.isCurrent("notices", controller)) return;
    noticeRows.value = nextRows;
    activeNoticeId.value = noticeRows.value.find((item) => item.id === pendingNoticeId.value)?.id || noticeRows.value[0]?.id || null;
    pendingNoticeId.value = null;
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("notices", controller)) return;
    const msg = extractApiError(error, "赛事公告加载失败");
    noticesError.value = msg;
    if (!noticeRows.value.length) {
      ui.error(msg);
    }
  } finally {
    if (requests.release("notices", controller)) {
      loadingNotices.value = false;
    }
  }
}
async function applyRouteNoticeQuery(rawNoticeId) {
  const noticeId = normalizePositiveId(rawNoticeId);
  pendingNoticeId.value = noticeId;
  if (!noticeId) {
    requests.cancel("notice-detail");
    return;
  }

  const existing = noticeRows.value.find((item) => Number(item.id) === noticeId);
  if (existing) {
    requests.cancel("notice-detail");
    activeNoticeId.value = existing.id;
    pendingNoticeId.value = null;
    return;
  }

  const controller = requests.replace("notice-detail");
  try {
    const { data } = await api.get(`/competition-notices/${noticeId}/`, {
      signal: controller.signal,
    });
    if (!requests.isCurrent("notice-detail", controller)) return;
    if (!data?.id) {
      pendingNoticeId.value = null;
      return;
    }
    if (data.series) activeSeries.value = data.series;
    if (data.year) activeNoticeYear.value = Number(data.year);
    if (data.stage) activeStage.value = normalizeStageValue(data.stage);
    if (activeBuiltinView.value === "notice") {
      await loadNotices();
    }
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("notice-detail", controller)) return;
    pendingNoticeId.value = null;
  } finally {
    requests.release("notice-detail", controller);
  }
}
function noticeBody(item) {
  const source = String(item.content_md || "").trim();
  const heading = source.match(/^#\s+([^\n]+)\n+/);
  return renderMarkdown(heading && heading[1].trim() === item.title.trim()
    ? source.slice(heading[0].length) : source);
}

function openNoticeDetail(id) {
  if (Number(activeNoticeId.value) === Number(id)) {
    activeNoticeId.value = null;
    syncNoticeQuery(null);
    return;
  }
  activeNoticeId.value = id;
  syncNoticeQuery(id);
}
function openNoticeFromSchedule(row) {
  activeTab.value = findSectionKeyByBuiltinView("notice", "notice");
  if (row.announcement_series) activeSeries.value = row.announcement_series;
  if (row.announcement_year) activeNoticeYear.value = Number(row.announcement_year);
  if (row.announcement_stage) activeStage.value = normalizeStageValue(row.announcement_stage);
  pendingNoticeId.value = Number(row.announcement);
  syncNoticeQuery(row.announcement);
  ensureNoticeLoaded(true);
}

function toggleNoticeEditor() {
  if (showNoticeEditor.value || editingNoticeId.value) {
    closeNoticeEditor();
    return;
  }
  showNoticeEditor.value = true;
}

function closeNoticeEditor() {
  resetNoticeForm();
  showNoticeEditor.value = false;
}

function resetNoticeForm() {
  editingNoticeId.value = null;
  noticeForm.title = "";
  noticeForm.content_md = NOTICE_CONTENT_TEMPLATE;
  noticeForm.series = seriesOptions.value[0]?.key || "icpc";
  noticeForm.year = new Date().getFullYear();
  noticeForm.stage = getStageOptionsBySeries(noticeForm.series)[0]?.key || "general";
  noticeForm.is_visible = true;
  normalizeNoticeForm();
}

function startEditNotice(item) {
  editingNoticeId.value = item.id;
  showNoticeEditor.value = true;
  noticeForm.title = item.title || "";
  noticeForm.content_md = item.content_md || "";
  noticeForm.series = item.series || "icpc";
  noticeForm.year = item.year ?? new Date().getFullYear();
  noticeForm.stage = normalizeStageValue(item.stage);
  noticeForm.is_visible = Boolean(item.is_visible);
  normalizeNoticeForm();
  nextTick(() => safeScrollIntoView(noticeEditorRef.value, { behavior: "smooth", block: "start" }));
}
function canEditNotice(item) {
  return Boolean(auth.isAuthenticated && item?.can_edit);
}
async function submitNotice() {
  if (!canSubmitCompetition.value || !String(noticeForm.title || "").trim() || !String(noticeForm.content_md || "").trim()) {
    ui.info("请填写公告标题和正文内容。");
    return;
  }
  const payload = {
    title: String(noticeForm.title || "").trim(),
    content_md: noticeForm.content_md || "",
    series: noticeForm.series,
    year: Number(noticeForm.year),
    stage: noticeForm.stage,
    is_visible: canManageCompetition.value ? Boolean(noticeForm.is_visible) : false,
  };
  savingNotice.value = true;
  try {
    const editingId = editingNoticeId.value;
    const { data } = editingNoticeId.value
      ? await api.patch(`/competition-notices/${editingNoticeId.value}/`, payload)
      : await api.post("/competition-notices/", payload);
    ui.success(
      editingId
        ? canManageCompetition.value
          ? "赛事公告已更新"
          : "赛事公告修改已提交，等待管理员审核"
        : data?.status === "pending"
          ? "赛事公告已提交，等待管理员审核"
          : "赛事公告已发布",
    );
    pendingNoticeId.value = editingId && !canManageCompetition.value ? editingId : data?.id || null;
    closeNoticeEditor();
    await Promise.all([loadNoticeTaxonomy(), loadNoticeOptions(), loadNotices(), ...(scheduleInitialized.value ? [loadSchedules()] : [])]);
  } catch (error) {
    ui.error(extractApiError(error, "赛事公告提交失败"));
  } finally {
    savingNotice.value = false;
  }
}

async function removeNotice(item) {
  if (!canManageCompetition.value || removingNoticeId.value === item.id) return;
  const confirmed = await ui.confirm({
    title: "删除赛事公告",
    message: `确认删除赛事公告“${item.title || "未命名"}”吗？此操作不可撤销。`,
    confirmText: "确认删除",
    cancelText: "保留",
    tone: "danger",
  });
  if (!confirmed) return;

  removingNoticeId.value = item.id;
  try {
    await api.delete(`/competition-notices/${item.id}/`);
    ui.success("赛事公告已删除");
    if (editingNoticeId.value === item.id) closeNoticeEditor();
    await Promise.all([loadNoticeTaxonomy(), loadNoticeOptions(), loadNotices(), ...(scheduleInitialized.value ? [loadSchedules()] : [])]);
  } catch (error) {
    ui.error(extractApiError(error, "赛事公告删除失败"));
  } finally {
    removingNoticeId.value = null;
  }
}

async function ensureScheduleLoaded(force = false) {
  if (scheduleInitialized.value && !force) return;
  scheduleInitialized.value = true;
  await Promise.all([loadScheduleYears(), loadNoticeOptions()]);
  await loadSchedules();
}

async function ensureNoticeLoaded(force = false) {
  if (noticeInitialized.value && !force) return;
  noticeInitialized.value = true;
  await Promise.all([loadNoticeTaxonomy(), loadNoticeOptions()]);
  resetNoticeForm();
  await loadNotices();
}

watch(() => route.query.tab, (value) => { activeTab.value = normalizeZoneTab(value); }, { immediate: true });
watch(() => resolvedZoneSections.value, () => { const normalized = normalizeZoneTab(route.query.tab); activeTab.value = normalized; syncZoneTabToRoute(normalized); }, { deep: true });
watch(() => activeScheduleYear.value, () => { if (activeBuiltinView.value === "schedule") loadSchedules(); });
watch(() => activeSeries.value, () => { normalizeNoticeFilter(); if (activeBuiltinView.value === "notice") loadNotices(); });
watch(() => [activeNoticeYear.value, activeStage.value], () => { if (activeBuiltinView.value === "notice") loadNotices(); });
watch(
  () => activeBuiltinView.value,
  async (value) => {
    if (value === "schedule") {
      await ensureScheduleLoaded();
      if (route.query.schedule) {
        await applyRouteScheduleQuery(route.query.schedule);
      }
      return;
    }
    if (value === "notice") {
      await ensureNoticeLoaded();
      if (pendingNoticeId.value) {
        await applyRouteNoticeQuery(pendingNoticeId.value);
      }
    }
  }
);
watch(
  () => route.query.notice,
  async (value) => {
    if (activeBuiltinView.value !== "notice" && String(route.query.tab || "").trim() !== findSectionKeyByBuiltinView("notice", "notice")) {
      pendingNoticeId.value = normalizePositiveId(value);
      return;
    }
    await ensureNoticeLoaded();
    await applyRouteNoticeQuery(value);
  },
  { immediate: true }
);
watch(
  () => route.query.schedule,
  async (value) => {
    if (activeBuiltinView.value === "schedule") {
      await ensureScheduleLoaded();
      await applyRouteScheduleQuery(value);
    } else {
      focusedScheduleId.value = normalizePositiveId(value);
    }
  },
  { immediate: true }
);

onMounted(async () => {
  await loadCompetitionZoneNav();
  const normalized = normalizeZoneTab(route.query.tab);
  activeTab.value = normalized;
  syncZoneTabToRoute(normalized);
  try {
    if (activeBuiltinView.value === "schedule") {
      await ensureScheduleLoaded();
      await applyRouteScheduleQuery(route.query.schedule);
    } else if (activeBuiltinView.value === "notice") {
      await ensureNoticeLoaded();
      await applyRouteNoticeQuery(route.query.notice);
    }
  } catch (error) {
    ui.error(extractApiError(error, "赛事专区初始化失败"));
  }
});
</script>

<style scoped>
.competition-zone { width:min(1224px,100%);margin:auto;display:grid;grid-template-columns:minmax(0,1fr);gap:22px; }
.zone-header { display: grid; gap: 6px; }
.zone-header h1 { font-size:clamp(26px,2.4vw,34px);letter-spacing:-.03em; }
.zone-header .zone-description {font-size:14px;color:var(--ui-text-muted);line-height:1.65;}
.zone-description :deep(p) { margin: 0; }
.zone-description :deep(a) { color: var(--ui-primary); text-decoration: underline; text-underline-offset: 2px; }
.meta { color: var(--ui-text-muted); }
.zone-block { display: grid; gap: 16px; }
.zone-contributors {font-size:13px;}
.toolbar, .action-row, .table-actions, .year-tabs, .chips { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.toolbar { justify-content: space-between; }
.editor-card, .list-card, .detail-card, .notice-filter { border-top: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent); padding-top: 18px; }
.editor-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.editor-card-head h2 {
  margin: 0;
}
.editor-form {
  display: grid;
  gap: 12px;
}
.field-stack {
  display: grid;
  gap: 6px;
}
.field-label {
  font-size: 12px;
  font-weight: 700;
  color: var(--ui-text-muted);
}
.notice-list {
  display: grid;
  gap: 10px;
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}
.notice-list.is-loading {
  opacity: 0.56;
  pointer-events: none;
}
.form-grid { display: grid; gap: 10px; }
.form-grid--schedule { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.form-grid--notice { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.form-span { grid-column: 1 / -1; }
.notice-layout { display: grid; grid-template-columns: 260px minmax(0, 1fr); gap: 24px; align-items: start; }
.notice-main { min-width: 0; display: grid; gap: 16px; }
.notice-filter { position: sticky; top: 88px; display: grid; gap: 12px; }
.notice-filter-tree { display: grid; gap: 10px; }
.notice-filter-group {
  border: 1px solid color-mix(in srgb, var(--ui-border) 90%, transparent);
  border-radius: calc(var(--radius-sm) + 4px);
  overflow: hidden;
  background: color-mix(in srgb, var(--ui-bg-muted) 72%, transparent);
}
.notice-filter-group--active {
  border-color: color-mix(in srgb, var(--ui-primary) 28%, transparent);
  background: color-mix(in srgb, var(--ui-primary) 6%, var(--ui-bg-muted));
}
.notice-filter-series {
  width: 100%;
  border: 0;
  background: transparent;
  padding: 12px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  text-align: left;
  font-weight: 700;
  color: var(--ui-text-highlighted);
}
.notice-filter-series small {
  color: var(--ui-text-muted);
  font-size: 12px;
  font-weight: 600;
}
.notice-filter-children {
  display: grid;
  gap: 10px;
  padding: 0 14px 14px;
  border-top: 1px solid color-mix(in srgb, var(--ui-border) 88%, transparent);
}
.notice-filter-row {
  display: grid;
  gap: 6px;
}
.chips--nested {
  gap: 6px;
}
.filter-label { font-size: 13px; color: var(--ui-text-muted); }
.notice-list { display: grid; gap: 12px; }
.notice-row {
  display: grid;
  gap: 14px;
  padding: 14px 0;
  border-top: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
}
.notice-row:first-child {
  border-top: 0;
  padding-top: 0;
}
.notice-row-head {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 12px;
  align-items: start;
}
.notice-main-btn {
  border: 0;
  background: transparent;
  text-align: left;
  padding: 0;
  display: grid;
  gap: 4px;
}
.notice-row--active {
  padding-left: 12px;
  border-left: 3px solid color-mix(in srgb, var(--ui-primary) 24%, transparent);
}
.notice-detail-inline {
  display: grid;
  gap: 10px;
  padding: 2px 0 0;
}
.notice-detail-inline h2 {
  margin: 0;
}
.notice-textarea {
  min-height: 620px;
  line-height: 1.55;
  resize: vertical;
}
.schedule-filter-card {
  background: var(--ui-bg);
  border: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
  border-radius: var(--radius-2xl);
  box-shadow: 0 18px 45px rgba(15, 23, 42, 0.07);
  padding: 18px;
}
.schedule-filter-row {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 14px;
}
.schedule-filter-field {
  display: grid;
  gap: 8px;
}
.schedule-filter-field--search {
  flex: 1 1 320px;
  min-width: 240px;
}
.schedule-filter-label,
.schedule-filter-group-title {
  color: var(--ui-text-highlighted);
  font-size: 13px;
  font-weight: 800;
}
.schedule-search-input {
  width: 100%;
  height: 42px;
  border: 1px solid color-mix(in srgb, var(--ui-border) 88%, transparent);
  border-radius: 13px;
  padding: 0 14px;
  background: var(--ui-bg);
  color: var(--ui-text-highlighted);
  outline: none;
  transition: border-color 0.16s ease, box-shadow 0.16s ease;
}
.schedule-search-input:focus {
  border-color: color-mix(in srgb, var(--ui-primary) 60%, transparent);
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--ui-primary) 13%, transparent);
}
.schedule-filter-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.schedule-filter-btn {
  height: 42px;
  border: 0;
  border-radius: 13px;
  padding: 0 14px;
  background: color-mix(in srgb, var(--ui-primary) 10%, var(--ui-bg-muted));
  color: color-mix(in srgb, var(--ui-primary) 72%, var(--ui-text-highlighted));
  cursor: pointer;
  font-size: 13px;
  font-weight: 800;
  transition: transform 0.16s ease, box-shadow 0.16s ease, opacity 0.16s ease;
}
.schedule-filter-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 8px 18px rgba(15, 23, 42, 0.12);
}
.schedule-filter-btn:disabled {
  cursor: not-allowed;
  opacity: 0.62;
}
.schedule-filter-groups {
  display: grid;
  gap: 12px;
  margin-top: 16px;
}
.schedule-filter-group {
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr);
  gap: 12px;
  align-items: start;
}
.schedule-filter-group-title {
  padding-top: 7px;
  white-space: nowrap;
}
.schedule-filter-tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.schedule-filter-tag {
  border: 1px solid transparent;
  border-radius: 999px;
  padding: 6px 11px;
  cursor: pointer;
  font-size: 12px;
  font-weight: 800;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-fast, 150ms) var(--ease-out, ease);
}
@media (hover: hover) {
  .schedule-filter-tag:hover {
    transform: translate3d(0, -1px, 0);
  }
}
.schedule-filter-tag:active {
  transform: scale(0.96);
  transition-duration: var(--dur-press, 90ms);
}
.schedule-filter-tag--year {
  background: color-mix(in srgb, #10b981 14%, var(--ui-bg));
  color: color-mix(in srgb, #10b981 82%, var(--ui-text-highlighted));
}
.schedule-filter-tag--category {
  background: color-mix(in srgb, #3b82f6 14%, var(--ui-bg));
  color: color-mix(in srgb, #3b82f6 82%, var(--ui-text-highlighted));
}
.schedule-filter-tag--place {
  background: color-mix(in srgb, #f97316 14%, var(--ui-bg));
  color: color-mix(in srgb, #f97316 82%, var(--ui-text-highlighted));
}
.schedule-filter-tag--status {
  background: color-mix(in srgb, #ec4899 14%, var(--ui-bg));
  color: color-mix(in srgb, #ec4899 82%, var(--ui-text-highlighted));
}
.schedule-filter-tag.is-active {
  background: var(--ui-primary);
  color: var(--ui-text-inverted, #fff);
  border-color: color-mix(in srgb, var(--ui-primary) 70%, var(--ui-text-highlighted));
}
.schedule-filter-result {
  margin: 14px 0 0;
  color: var(--ui-text-muted);
  font-size: 13px;
}
.schedule-empty-card {
  padding: 28px 18px;
  border-radius: var(--radius-2xl);
  background: var(--ui-bg);
  border: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
  color: var(--ui-text-muted);
  text-align: center;
}
.schedule-table-wrap {
  overflow-x: auto;
  background: var(--ui-bg);
  border: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
  border-radius: var(--radius-2xl);
  box-shadow: var(--shadow-sm);
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}
.schedule-table-wrap.is-loading {
  opacity: 0.56;
  pointer-events: none;
}
.schedule-table {
  width: 100%;
  min-width: 1180px;
  border-collapse: separate;
  border-spacing: 0;
  table-layout: fixed;
}
.schedule-col-name { width: 21%; }
.schedule-col-tags { width: 18%; }
.schedule-col-period { width: 17%; }
.schedule-col-location { width: 13%; }
.schedule-col-contact { width: 12%; }
.schedule-col-notice { width: 9%; }
.schedule-col-actions { width: 10%; }
.schedule-table thead {
  background: var(--ui-bg-muted);
  color: var(--ui-text-highlighted);
}
.schedule-table th,
.schedule-table td {
  padding: 16px 14px;
  border-bottom: 1px solid color-mix(in srgb, var(--ui-border) 80%, transparent);
  text-align: left;
  vertical-align: middle;
}
.schedule-table th {
  font-size: 13px;
  font-weight: 800;
  color: var(--ui-text-highlighted);
  letter-spacing: 0.02em;
  white-space: nowrap;
}
.schedule-table td {
  font-size: 14px;
}
.schedule-table tbody tr {
  transition: background-color var(--dur-fast, 150ms) var(--ease-standard, ease);
}
.schedule-table tbody tr:hover {
  background: color-mix(in srgb, var(--ui-bg-muted) 72%, transparent);
}
.schedule-table tbody tr.schedule-row--focused {
  background: color-mix(in srgb, var(--ui-primary) 12%, transparent);
  outline: 2px solid color-mix(in srgb, var(--ui-primary) 44%, transparent);
  outline-offset: -2px;
}
.schedule-table tbody tr:last-child td {
  border-bottom: 0;
}
.schedule-table__title {
  display: grid;
  gap: 5px;
  font-weight: 700;
  color: var(--ui-text-highlighted);
  line-height: 1.45;
}
.schedule-table__title span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.schedule-table__title small {
  color: var(--ui-text-muted);
  font-size: 12px;
  font-weight: 700;
}
.schedule-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.schedule-tag {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 4px 9px;
  font-size: 12px;
  font-weight: 800;
  line-height: 1.2;
  white-space: nowrap;
}
.schedule-tag--year {
  background: color-mix(in srgb, #10b981 14%, var(--ui-bg));
  color: color-mix(in srgb, #10b981 82%, var(--ui-text-highlighted));
}
.schedule-tag--category {
  background: color-mix(in srgb, #3b82f6 14%, var(--ui-bg));
  color: color-mix(in srgb, #3b82f6 82%, var(--ui-text-highlighted));
}
.schedule-tag--place {
  background: color-mix(in srgb, #f97316 14%, var(--ui-bg));
  color: color-mix(in srgb, #f97316 82%, var(--ui-text-highlighted));
}
.schedule-tag--upcoming {
  background: color-mix(in srgb, #ec4899 14%, var(--ui-bg));
  color: color-mix(in srgb, #ec4899 82%, var(--ui-text-highlighted));
}
.schedule-tag--past {
  background: var(--ui-bg-muted);
  color: var(--ui-text-muted);
}
.schedule-period {
  display: grid;
  gap: 4px;
}
.schedule-period strong {
  color: var(--ui-text-highlighted);
  font-size: 13px;
}
.schedule-period span {
  color: var(--ui-text-muted);
  font-size: 12px;
  font-weight: 700;
}
.schedule-cell-ellipsis {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.schedule-link-pill {
  display: inline-flex;
  max-width: 100%;
  align-items: center;
  justify-content: center;
  border: 1px solid color-mix(in srgb, var(--ui-primary) 24%, var(--ui-border));
  border-radius: 999px;
  padding: 5px 10px;
  background: color-mix(in srgb, var(--ui-primary) 12%, var(--ui-bg));
  color: var(--ui-primary);
  cursor: pointer;
  font-size: 12px;
  font-weight: 800;
  text-decoration: none;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  transition:
    transform var(--dur-fast, 150ms) var(--ease-out, ease),
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease);
}
@media (hover: hover) {
  .schedule-link-pill:hover {
    transform: translate3d(0, -1px, 0);
    border-color: color-mix(in srgb, var(--ui-primary) 52%, var(--ui-border));
  }
}
.schedule-link-pill--notice {
  border: 0;
}

.schedule-row--muted {
  opacity: 0.68;
}
@media (max-width: 960px) { .notice-layout { grid-template-columns: 1fr; } .notice-filter { position: static; } }
@media (max-width: 720px) {
  .form-grid--schedule, .form-grid--notice, .notice-row-head { grid-template-columns: 1fr; }
  .schedule-filter-row { align-items: stretch; }
  .schedule-filter-actions { width: 100%; }
  .schedule-filter-btn { flex: 1 1 0; }
  .schedule-filter-group { grid-template-columns: 1fr; gap: 8px; }
  .schedule-filter-group-title { padding-top: 0; }
}

.competition-zone .zone-block {padding:0;border:none;box-shadow:none;background:none;grid-template-columns:minmax(0,1fr);}
.schedule-filter-card {box-shadow:none;border:1px solid var(--ui-border);padding:16px 20px;}
.schedule-filter-field--search {position:relative;min-width:0;flex:1;}
.schedule-filter-field--search > svg {position:absolute;left:13px;top:12px;color:var(--ui-text-muted);z-index:1;pointer-events:none;}
.schedule-filter-field :deep(.schedule-search-input) {
  min-width:0;width:100%;height:40px;border:1px solid var(--ui-border);padding:0 12px 0 38px;
  font-size:14px;background:var(--ui-bg);border-radius:var(--radius-lg);
}
.schedule-filter-field :deep(.schedule-search-input:focus) {outline:2px solid var(--focus-ring);border-color:var(--ui-primary);}
.schedule-filter-actions .schedule-filter-btn {display:flex;align-items:center;justify-content:center;gap:6px;height:40px;background:var(--ui-bg-muted);border:1px solid var(--ui-border);border-radius:8px;color:var(--ui-text-toned);}
.schedule-filter-tag-list .schedule-filter-tag {background:transparent;border:none;box-shadow:none;color:var(--ui-text-toned);border-radius:7px;padding:6px 11px;font-size:13px;font-weight:500;min-height:30px;transform:none;}
.schedule-filter-tag-list .schedule-filter-tag:hover {background:var(--ui-bg-muted);}
.schedule-filter-tag-list .schedule-filter-tag.is-active {color:var(--ui-primary-text);background:var(--ui-color-primary-50);box-shadow:inset 0 0 0 1px var(--ui-color-primary-200);}
.schedule-filter-groups {gap:7px;}
.schedule-filter-group {grid-template-columns:76px minmax(0,1fr);align-items:center;}
.schedule-filter-group-title {font-size:13px;font-weight:500;color:var(--ui-text-muted);padding:0;}
.schedule-table-wrap {box-shadow:none;border-radius:12px;min-width:0;}
.schedule-table {min-width:0;}
.schedule-col-tags {width:11%;}
.schedule-col-notice {width:16%;}
.schedule-table td {font-size:14px;}
.schedule-table .schedule-link-pill {max-width:100%;white-space:normal;text-align:left;line-height:1.5;overflow-wrap:anywhere;}
.notice-layout .notice-filter,.notice-layout .list-card {border:0;padding:0;}
.notice-filter h3,.toolbar h2 {font-size:18px;}
.notice-filter-tree {gap:4px;}
.notice-filter-tree .notice-filter-group {border:none;background:transparent;}
.notice-filter-series {font-weight:500;font-size:14px;border-radius:9px}
.notice-filter-series small {font-variant-numeric:tabular-nums;font-weight:500}
.notice-filter-series[aria-pressed=true] small {color:inherit}
.notice-filter-children .btn {background:var(--ui-bg);border:1px solid var(--ui-border);color:var(--ui-text-toned);box-shadow:none}
.notice-filter-children .btn:hover {border-color:var(--ui-primary)}
.notice-filter-children .btn-accent {color:var(--ui-primary-text);border-color:var(--ui-color-primary-200);background:var(--ui-color-primary-50)}
.notice-filter-group:focus-within {overflow:visible}
.notice-filter-group--active .notice-filter-series,.notice-filter-series:hover {color:var(--ui-primary-text);background:var(--ui-color-primary-50);}
.notice-filter-children {padding:12px;border:0;}
.notice-list {gap:10px;}
.notice-list .notice-row {
  border:1px solid var(--ui-border);border-radius:12px;padding:16px 20px;
  grid-template-columns:minmax(0,1fr);gap:0;background:var(--ui-bg);
}
.notice-row-head {align-items:center;gap:0;}
.notice-main-btn {grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:5px 12px;width:100%;white-space:normal;}
.notice-main-btn strong {font-size:16px;line-height:1.5;overflow-wrap:anywhere;}
.notice-main-btn .meta {grid-column:1/-1;font-size:13px;}
.notice-main-btn svg {color:var(--ui-text-muted);}
.notice-main-btn[aria-expanded=true] svg {transform:rotate(180deg);}
.notice-row--active strong,.notice-main-btn:hover strong {color:var(--ui-primary-text);}
.notice-detail-inline {border-top:1px solid var(--ui-border);margin-top:14px;padding-top:12px;min-width:0;}
.notice-detail-inline .markdown {font-size:15px;}
.notice-detail-inline :deep(h1) {font-size:20px;}
.notice-detail-inline :deep(.markdown > :first-child) {margin-top:0;}
@media(max-width:960px) {
  .notice-filter-tree {grid-template-columns:repeat(2,minmax(0,1fr));}
  .notice-filter-tree .notice-filter-group {display:contents}
  .notice-filter-tree .notice-filter-group:first-child .notice-filter-series {grid-column:1/-1}
  .notice-filter-tree .notice-filter-children {order:1;grid-column:1/-1;padding:10px 4px}
  .notice-filter-row {grid-template-columns:36px minmax(0,1fr);align-items:baseline}
  .notice-filter-tree .notice-filter-series {min-height:40px;gap:4px;font-size:13px}
  .notice-filter-series {background:var(--ui-bg-muted);padding:9px;}
  .notice-filter {grid-template-columns:minmax(0,1fr);}
  .notice-filter-tree {grid-column:1/-1;}
  .schedule-table-wrap {border:none;background:none;overflow:visible;}
  .schedule-table,.schedule-table tbody {display:grid;gap:12px;}
  .schedule-table thead,.schedule-table colgroup {display:none;}
  .schedule-table tr {display:grid;grid-template-columns:minmax(0,1fr);gap:9px;border:1px solid var(--ui-border);padding:16px;border-radius:12px;background:var(--ui-bg);}
  .schedule-table tbody td {display:flex;flex-wrap:wrap;align-items:center;gap:8px;border:0;padding:0;white-space:normal;max-width:none;}
  .schedule-table td[data-label]::before {content:attr(data-label);color:var(--ui-text-muted);font-size:13px;}
  .schedule-table .schedule-table__title span {font-size:16px;white-space:normal;}
  .schedule-period {display:flex;flex-wrap:wrap;gap:6px;}
}
@media(max-width:720px) {
  .competition-zone {gap:16px;}
  .schedule-filter-card {padding:12px;}
  .schedule-filter-row {display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px;}
  .schedule-filter-actions:has(> :nth-child(2)) {grid-column:1/-1;}
  .schedule-filter-actions .schedule-filter-btn {padding:0 10px;}
  .schedule-filter-group {display:grid;grid-template-columns:56px minmax(0,1fr);gap:6px;}
  .schedule-filter-tag-list {gap:3px;}
  .schedule-filter-tag-list .schedule-filter-tag {padding:5px 8px;}
  .notice-list .notice-row {padding:14px;}
}
</style>
