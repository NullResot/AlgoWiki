<template>
  <section class="school-survey-page">
    <CompetitionTabs />
    <header class="survey-hero">
      <div>
        <h1>高校调研</h1>
        <p class="meta">已收录 {{ schools.length }} 所院校的算法竞赛队信息。训练、经费及奖励政策以各校当年文件为准。</p>
      </div>
    </header>

    <section class="survey-toolbar">
      <div class="search-box">
        <span class="search-icon" aria-hidden="true"></span>
        <UInput variant="none"
          v-model="schoolQuery"
          class="field-shell" :ui="{ base: 'search-input' }"
          type="text"
          placeholder="搜索院校、省份或城市"
          aria-label="搜索学校" />
        <UButton variant="ghost" color="neutral"
          v-if="schoolQuery"
          type="button"
          class="survey-search-clear"
          aria-label="清空搜索词"
          @click="schoolQuery = ''"
        >
          ×
        </UButton>
      </div>
      <UButton variant="outline" color="neutral" type="button" class="btn" :disabled="loadingSchools" @click="loadSchools">
        {{ loadingSchools ? "刷新中..." : "刷新" }}
      </UButton>
      <UButton variant="ghost" color="neutral"
        v-if="auth.isManager"
        type="button"
        class="btn btn-ghost"
        @click="openAddSchoolModal"
      >
        添加学校
      </UButton>
    </section>

    <SkeletonBlock
      v-if="loadingSchools && !schools.length"
      :lines="5"
      :line-height="18"
      label="正在加载参赛院校列表"
      class="card empty-card"
    />
    <EmptyErrorState
      v-else-if="schoolsError && !schools.length"
      tone="error"
      title="学校列表加载失败"
      :description="schoolsError"
      action-label="重新加载"
      :busy="loadingSchools"
      class="card empty-card"
      @action="loadSchools"
    />
    <EmptyErrorState
      v-else-if="!filteredSchools.length"
      title="没有找到匹配的学校"
      :description="schoolQuery.trim() ? '试试更换关键词，或清空搜索查看全部学校。' : '当前暂未收录参赛院校。'"
      :action-label="schoolQuery.trim() ? '清空搜索' : ''"
      class="card empty-card"
      @action="schoolQuery = ''"
    />
    <section v-else class="school-grid" :class="{ 'is-loading': loadingSchools }" aria-label="参赛院校列表">
      <UButton variant="ghost" color="neutral"
        v-for="school in filteredSchools"
        :key="school.id"
        type="button"
        class="school-card card"
        @click="openSchoolActions(school)"
      >
        <img
          v-if="school.logo_url"
          class="school-logo"
          :src="school.logo_url"
          :alt="`${school.name} 校徽`"
          loading="lazy"
          decoding="async"
        />
        <span v-else class="school-logo school-logo--fallback">
          {{ schoolBadgeText(school) }}
        </span>
        <span class="school-card-main">
          <strong>{{ school.name }}</strong>
          <small>{{ schoolLocation(school) || "高校" }}</small>
        </span>
        <span class="school-card-meta tabular-nums">
          {{ school.submissions_count || 0 }} 份
        </span>
      </UButton>
    </section>

    <Teleport to="body">
      <Transition name="aw-modal">
        <div v-if="actionModalOpen && selectedSchool" class="modal-backdrop" @click.self="closeActionModal">
          <section class="action-modal aw-modal-panel card" role="dialog" aria-modal="true" :aria-label="selectedSchool.name">
            <header class="modal-head">
              <div>
                <p class="kicker">选择操作</p>
                <h2>{{ selectedSchool.name }}</h2>
                <p class="meta">{{ schoolLocation(selectedSchool) || "高校" }}</p>
              </div>
              <UButton variant="ghost" color="neutral" type="button" class="icon-close" aria-label="关闭弹窗" @click="closeActionModal">×</UButton>
            </header>
            <div class="action-list">
              <UButton variant="ghost" color="neutral" type="button" class="action-choice" :disabled="savingDraft" @click="startNewSubmission">
                <span class="choice-mark">+</span>
                <span>
                  <strong>{{ savingDraft ? "正在加载草稿..." : "提交新问卷" }}</strong>
                  <small>打开问卷窗口，关闭时自动保存草稿。</small>
                </span>
              </UButton>
              <UButton variant="ghost" color="neutral" type="button" class="action-choice" :disabled="savingDraft" @click="openSubmittedList">
                <span class="choice-mark choice-mark--soft">□</span>
                <span>
                  <strong>查看已提交问卷</strong>
                  <small>浏览该校已提交的多份问卷记录。</small>
                </span>
              </UButton>
            </div>
          </section>
        </div>
      </Transition>

      <Transition name="aw-modal">
        <div v-if="listModalOpen && selectedSchool" class="modal-backdrop" @click.self="closeListModal">
          <section class="list-modal aw-modal-panel card" role="dialog" aria-modal="true" aria-label="已提交问卷">
            <header class="modal-head">
              <div>
                <p class="kicker">已提交问卷</p>
                <h2>{{ selectedSchool.name }}</h2>
                <p class="meta">每次正式提交都会生成一条独立记录。</p>
              </div>
              <UButton variant="ghost" color="neutral" type="button" class="icon-close" aria-label="关闭弹窗" @click="closeListModal">×</UButton>
            </header>
            <SkeletonBlock v-if="loadingSubmissions && !submissions.length" :lines="4" :line-height="16" label="正在加载问卷记录" class="empty-inline" />
            <EmptyErrorState
              v-else-if="submissionsError && !submissions.length"
              tone="error"
              title="问卷列表加载失败"
              :description="submissionsError"
              action-label="重试"
              :busy="loadingSubmissions"
              class="empty-inline"
              @action="loadSubmissions"
            />
            <div v-else-if="!submissions.length" class="empty-inline">该校暂时没有已提交问卷。</div>
            <div v-else class="submission-list">
              <UButton variant="ghost" color="neutral"
                v-for="item in submissions"
                :key="item.id"
                type="button"
                class="submission-row"
                :disabled="loadingDetailId === item.id"
                @click="openSubmissionDetail(item)"
              >
                <span>
                  <strong class="tabular-nums">#{{ item.id }} 问卷记录</strong>
                  <small class="tabular-nums">{{ formatDateTime(item.submitted_at || item.updated_at) }}</small>
                </span>
                <span class="submission-author">
                  {{ loadingDetailId === item.id ? "加载中..." : item.author?.username || "已注销用户" }}
                </span>
              </UButton>
            </div>
          </section>
        </div>
      </Transition>

      <Transition name="aw-modal">
        <div v-if="formModalOpen" class="modal-backdrop form-backdrop" @click.self="closeFormModal">
          <section class="form-modal aw-modal-panel card" role="dialog" aria-modal="true" aria-label="提交新问卷">
            <header class="form-modal-head">
              <div>
                <p class="kicker">提交新问卷</p>
                <h2>{{ selectedSchool?.name || "高校问卷" }}</h2>
                <p class="meta">
                  {{ saveStatusText }}。所有问题均可选择性填写（单选再次点击可取消），关闭窗口会自动保存。
                </p>
              </div>
              <div class="form-head-actions">
                <UButton variant="ghost" color="neutral" type="button" class="btn btn-ghost" :disabled="savingDraft" @click="saveDraftNow">
                  {{ savingDraft ? "保存中..." : "保存草稿" }}
                </UButton>
                <UButton variant="ghost" color="neutral" type="button" class="icon-close" aria-label="关闭弹窗" @click="closeFormModal">×</UButton>
              </div>
            </header>
            <div class="form-modal-body">
              <QuestionnaireForm
                v-model="formData"
                :sections="questionnaireSections"
                :readonly="false"
                @change="scheduleAutosave"
              />
            </div>
            <footer class="form-modal-foot">
              <span class="meta">提交后会进入该学校的历史问卷列表，仍可再次提交新版本。</span>
              <UButton variant="outline" color="neutral" type="button" class="btn" :disabled="savingDraft || submitting" @click="closeFormModal">关闭</UButton>
              <UButton type="button" class="btn btn-accent" :disabled="submitting" @click="submitQuestionnaire">
                {{ submitting ? "提交中..." : "提交问卷" }}
              </UButton>
            </footer>
          </section>
        </div>
      </Transition>

      <Transition name="aw-modal">
        <div v-if="detailModalOpen && detailSubmission" class="modal-backdrop form-backdrop" @click.self="closeDetailModal">
          <section class="form-modal aw-modal-panel card" role="dialog" aria-modal="true" aria-label="查看已提交问卷">
            <header class="form-modal-head">
              <div>
                <p class="kicker tabular-nums">已提交问卷 #{{ detailSubmission.id }}</p>
                <h2>{{ detailSubmission.school_name || selectedSchool?.name || "高校问卷" }}</h2>
                <p class="meta tabular-nums">
                  提交时间：{{ formatDateTime(detailSubmission.submitted_at || detailSubmission.updated_at) }}
                </p>
              </div>
              <UButton variant="ghost" color="neutral" type="button" class="icon-close" aria-label="关闭弹窗" @click="closeDetailModal">×</UButton>
            </header>
            <div class="form-modal-body">
              <QuestionnaireForm
                v-if="detailQuestionnaireSections.length"
                v-model="detailFormData"
                :sections="detailQuestionnaireSections"
                :readonly="true"
              />
              <div v-else class="empty-inline">这份问卷暂时没有填写公开问题。</div>
            </div>
            <footer class="form-modal-foot">
              <span class="meta">
                已提交问卷仅展示已填写的问题，未填写项会自动隐藏。
              </span>
              <UButton type="button" class="btn btn-accent" @click="closeDetailModal">关闭</UButton>
            </footer>
          </section>
        </div>
      </Transition>

      <Transition name="aw-modal">
        <div v-if="addSchoolModalOpen" class="modal-backdrop" @click.self="closeAddSchoolModal">
          <section class="add-school-modal aw-modal-panel card" role="dialog" aria-modal="true" aria-label="添加学校">
            <header class="modal-head">
              <div>
                <p class="kicker">管理员工具</p>
                <h2>添加学校收集表</h2>
                <p class="meta">新增学校会立即进入调研列表，可被用户提交问卷。</p>
              </div>
              <UButton variant="ghost" color="neutral" type="button" class="icon-close" aria-label="关闭弹窗" @click="closeAddSchoolModal">×</UButton>
            </header>
            <form class="add-school-form" @submit.prevent="createSchool">
              <label class="admin-field admin-field--wide">
                <span class="field-label">学校名称</span>
                <UInput variant="none" v-model.trim="newSchool.name" class="field-shell" :ui="{ base: 'input' }" type="text" maxlength="120" required placeholder="例如：深圳职业技术大学" />
              </label>
              <label class="admin-field">
                <span class="field-label">简称</span>
                <UInput variant="none" v-model.trim="newSchool.abbreviation" class="field-shell" :ui="{ base: 'input' }" type="text" maxlength="40" placeholder="例如：SZPU" />
              </label>
              <label class="admin-field">
                <span class="field-label">类型</span>
                <FieldSelect v-model="newSchool.school_type" class="input"
                  :items="[{ label: '本科/大学', value: 'university' }, { label: '高职/专科/其他', value: 'other' }]" />
              </label>
              <label class="admin-field">
                <span class="field-label">省份</span>
                <UInput variant="none" v-model.trim="newSchool.province" class="field-shell" :ui="{ base: 'input' }" type="text" maxlength="80" placeholder="例如：广东省" />
              </label>
              <label class="admin-field">
                <span class="field-label">城市</span>
                <UInput variant="none" v-model.trim="newSchool.city" class="field-shell" :ui="{ base: 'input' }" type="text" maxlength="80" placeholder="例如：深圳市" />
              </label>
              <footer class="add-school-actions">
                <UButton variant="outline" color="neutral" type="button" class="btn" @click="closeAddSchoolModal">取消</UButton>
                <UButton type="submit" class="btn btn-accent" :disabled="creatingSchool">
                  {{ creatingSchool ? "添加中..." : "添加学校" }}
                </UButton>
              </footer>
            </form>
          </section>
        </div>
      </Transition>
    </Teleport>
  </section>
</template>

<script setup>
import CompetitionTabs from "../components/CompetitionTabs.vue";
import { computed, defineComponent, h, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";

import EmptyErrorState from "../components/EmptyErrorState.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { getCaptchaProof, captchaErrorMessage } from "../composables/useCaptcha";
import { useOverlayA11y } from "../composables/useOverlayA11y";
import { questionnaireSections } from "../data/schoolSurveyQuestionnaire";
import api from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { extractApiError } from "../utils/format";

const QuestionnaireForm = defineComponent({
  name: "QuestionnaireForm",
  props: {
    modelValue: {
      type: Object,
      required: true,
    },
    sections: {
      type: Array,
      required: true,
    },
    readonly: {
      type: Boolean,
      default: false,
    },
  },
  emits: ["update:modelValue", "change"],
  setup(props, { emit }) {
    const updateValue = (key, value) => {
      emit("update:modelValue", {
        ...(props.modelValue || {}),
        [key]: value,
      });
      emit("change");
    };
    const ensureArray = (key) => {
      const value = props.modelValue?.[key];
      return Array.isArray(value) ? value : [];
    };
    const ensureMatrix = (key) => {
      const value = props.modelValue?.[key];
      return value && typeof value === "object" && !Array.isArray(value) ? value : {};
    };
    const toggleCheckbox = (key, option, checked) => {
      const current = ensureArray(key);
      const next = checked
        ? Array.from(new Set([...current, option]))
        : current.filter((item) => item !== option);
      updateValue(key, next);
    };
    const matrixCellValue = (field, row, column) => {
      const matrix = ensureMatrix(field.key);
      const rowValue = matrix[row.key];
      if (rowValue && typeof rowValue === "object" && !Array.isArray(rowValue)) {
        return rowValue[column.key] ?? "";
      }
      if ((field.columns || []).length === 1) {
        return rowValue ?? "";
      }
      return "";
    };
    const updateMatrixCell = (field, row, column, value) => {
      const matrix = ensureMatrix(field.key);
      const currentRow =
        matrix[row.key] && typeof matrix[row.key] === "object" && !Array.isArray(matrix[row.key])
          ? matrix[row.key]
          : {};
      updateValue(field.key, {
        ...matrix,
        [row.key]: {
          ...currentRow,
          [column.key]: value,
        },
      });
    };
    const matrixRows = (field) => {
      const rows = field.rows || [];
      if (!props.readonly) return rows;
      return rows.filter((row) =>
        (field.columns || []).some((column) => String(matrixCellValue(field, row, column) ?? "").trim())
      );
    };
    const renderMatrixCell = (field, row, column) => {
      const value = matrixCellValue(field, row, column);
      const options = column.options || row.options;
      if (props.readonly) {
        return h("td", { class: "matrix-value" }, String(value || ""));
      }
      if (options?.length) {
        return h("td", [
          h(
            "select",
            {
              class: "input matrix-input",
              value,
              onChange: (event) => updateMatrixCell(field, row, column, event.target.value),
            },
            [
              h("option", { value: "" }, "未填写"),
              ...options.map((option) => h("option", { key: option, value: option }, option)),
            ]
          ),
        ]);
      }
      return h("td", [
        h("input", {
          class: "input matrix-input",
          type: "text",
          value,
          placeholder: column.placeholder || row.placeholder || "",
          onInput: (event) => updateMatrixCell(field, row, column, event.target.value),
        }),
      ]);
    };
    const renderMatrixField = (field, label) => {
      const rows = matrixRows(field);
      if (props.readonly && !rows.length) return null;
      return h("fieldset", { class: "survey-field survey-field--wide", key: field.key }, [
        label,
        h("div", { class: "matrix-scroll" }, [
          h("table", { class: "survey-matrix" }, [
            h("thead", [
              h("tr", [
                h("th", "项目"),
                ...(field.columns || []).map((column) => h("th", { key: column.key }, column.label)),
              ]),
            ]),
            h(
              "tbody",
              rows.map((row) =>
                h("tr", { key: row.key }, [
                  h("th", { scope: "row" }, row.label),
                  ...(field.columns || []).map((column) => renderMatrixCell(field, row, column)),
                ])
              )
            ),
          ]),
        ]),
      ]);
    };
    const inputValue = (key) => {
      const value = props.modelValue?.[key];
      if (Array.isArray(value)) return value.join("、");
      if (value && typeof value === "object") return "";
      return value ?? "";
    };
    const readonlyFieldClass = (field) =>
      field.type === "text" ? "survey-field" : "survey-field survey-field--wide";

    return () =>
      h(
        "div",
        { class: "questionnaire-form" },
        props.sections.map((section, sectionIndex) =>
          h("section", { class: "questionnaire-section", key: section.key }, [
            h("header", { class: "questionnaire-section-head" }, [
              h("span", { class: "section-index" }, String(sectionIndex + 1).padStart(2, "0")),
              h("div", [
                h("h3", section.title),
                section.description ? h("p", { class: "meta" }, section.description) : null,
              ]),
            ]),
            h(
              "div",
              { class: "questionnaire-fields" },
              section.fields.map((field) => {
                const label = h("span", { class: "field-label" }, field.label);
                if (field.type === "matrix") {
                  return renderMatrixField(field, label);
                }
                if (props.readonly) {
                  return h("label", { class: readonlyFieldClass(field), key: field.key }, [
                    label,
                    h("div", { class: "readonly-value" }, inputValue(field.key)),
                  ]);
                }
                if (field.type === "textarea") {
                  return h("label", { class: "survey-field survey-field--wide", key: field.key }, [
                    label,
                    h("textarea", {
                      class: "textarea",
                      value: inputValue(field.key),
                      placeholder: field.placeholder || "",
                      readonly: props.readonly,
                      rows: 4,
                      onInput: (event) => updateValue(field.key, event.target.value),
                    }),
                  ]);
                }
                if (field.type === "radio") {
                  return h("fieldset", { class: "survey-field survey-field--wide", key: field.key }, [
                    label,
                    h(
                      "div",
                      { class: "choice-grid" },
                      field.options.map((option) =>
                        h("label", { class: "choice-pill", key: option }, [
                          h("input", {
                            type: "radio",
                            name: field.key,
                            value: option,
                            checked: props.modelValue?.[field.key] === option,
                            disabled: props.readonly,
                            onClick: () => {
                              if (!props.readonly && props.modelValue?.[field.key] === option) {
                                updateValue(field.key, "");
                              }
                            },
                            onChange: () => updateValue(field.key, option),
                          }),
                          h("span", option),
                        ])
                      )
                    ),
                  ]);
                }
                if (field.type === "checkbox") {
                  return h("fieldset", { class: "survey-field survey-field--wide", key: field.key }, [
                    label,
                    h(
                      "div",
                      { class: "choice-grid" },
                      field.options.map((option) =>
                        h("label", { class: "choice-pill", key: option }, [
                          h("input", {
                            type: "checkbox",
                            value: option,
                            checked: ensureArray(field.key).includes(option),
                            disabled: props.readonly,
                            onChange: (event) => toggleCheckbox(field.key, option, event.target.checked),
                          }),
                          h("span", option),
                        ])
                      )
                    ),
                  ]);
                }
                return h("label", { class: "survey-field", key: field.key }, [
                  label,
                  h("input", {
                    class: "input",
                    type: "text",
                    value: inputValue(field.key),
                    placeholder: field.placeholder || "",
                    readonly: props.readonly,
                    onInput: (event) => updateValue(field.key, event.target.value),
                  }),
                ]);
              })
            ),
          ])
        )
      );
  },
});

const router = useRouter();
const auth = useAuthStore();
const ui = useUiStore();

const schools = ref([]);
const schoolQuery = ref("");
const loadingSchools = ref(false);
const schoolsError = ref("");
const selectedSchool = ref(null);
const actionModalOpen = ref(false);
const listModalOpen = ref(false);
const submissions = ref([]);
const loadingSubmissions = ref(false);
const submissionsError = ref("");
const loadingDetailId = ref(null);
const formModalOpen = ref(false);
const currentDraft = ref(null);
const formData = ref({});
const savingDraft = ref(false);
const submitting = ref(false);
const hasUnsavedDraftChanges = ref(false);
const lastSavedAt = ref("");
const detailModalOpen = ref(false);
const detailSubmission = ref(null);
const detailFormData = ref({});
const addSchoolModalOpen = ref(false);
const creatingSchool = ref(false);
const newSchool = ref(buildEmptySchoolForm());
let autosaveTimer = null;

const defaultFormData = computed(() => {
  const payload = {};
  for (const section of questionnaireSections) {
    for (const field of section.fields) {
      if (field.type === "checkbox") {
        payload[field.key] = [];
      } else if (field.type === "matrix") {
        payload[field.key] = {};
      } else {
        payload[field.key] = "";
      }
    }
  }
  return payload;
});

const filteredSchools = computed(() => {
  const query = schoolQuery.value.trim().toLowerCase();
  if (!query) return schools.value;
  return schools.value.filter((school) => {
    const haystack = [
      school.name,
      school.abbreviation,
      school.province,
      school.city,
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    return haystack.includes(query);
  });
});

const saveStatusText = computed(() => {
  if (savingDraft.value) return "草稿保存中";
  if (lastSavedAt.value) return `草稿已保存于 ${lastSavedAt.value}`;
  return "草稿尚未保存";
});

const detailQuestionnaireSections = computed(() =>
  questionnaireSections
    .map((section) => ({
      ...section,
      fields: section.fields.filter((field) => hasFilledValue(detailFormData.value?.[field.key])),
    }))
    .filter((section) => section.fields.length > 0)
);

watch(
  () => auth.isAuthenticated,
  (isAuthenticated) => {
    if (!isAuthenticated) {
      closeActionModal();
      closeListModal();
      formModalOpen.value = false;
      detailModalOpen.value = false;
      closeAddSchoolModal();
    }
  }
);

function buildEmptySchoolForm() {
  return {
    name: "",
    abbreviation: "",
    school_type: "university",
    province: "",
    city: "",
  };
}

function hasFilledValue(value) {
  if (Array.isArray(value)) return value.some((item) => String(item || "").trim());
  if (value && typeof value === "object") {
    return Object.values(value).some((row) => {
      if (row && typeof row === "object" && !Array.isArray(row)) {
        return Object.values(row).some((cell) => String(cell ?? "").trim());
      }
      return String(row ?? "").trim();
    });
  }
  return String(value ?? "").trim().length > 0;
}

function normalizeListPayload(data) {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

function ensureAuthenticated() {
  if (auth.isAuthenticated) return true;
  ui.info("请先登录后再提交或查看高校问卷。", "需要登录");
  router.push({
    name: "auth",
    query: { redirect: router.currentRoute.value.fullPath || "/school-surveys" },
  });
  return false;
}

async function loadSchools() {
  loadingSchools.value = true;
  schoolsError.value = "";
  try {
    const { data } = await api.get("/school-survey-schools/");
    schools.value = normalizeListPayload(data);
  } catch (error) {
    const msg = extractApiError(error, "学校列表加载失败。");
    schoolsError.value = msg;
    if (!schools.value.length) {
      ui.error(msg);
    }
  } finally {
    loadingSchools.value = false;
  }
}

function openAddSchoolModal() {
  if (!auth.isManager) return;
  newSchool.value = buildEmptySchoolForm();
  addSchoolModalOpen.value = true;
}

function closeAddSchoolModal() {
  addSchoolModalOpen.value = false;
  creatingSchool.value = false;
}

async function createSchool() {
  const name = String(newSchool.value.name || "").trim();
  if (!name) {
    ui.error("请填写学校名称。");
    return;
  }
  creatingSchool.value = true;
  try {
    const { data } = await api.post("/school-survey-schools/", {
      name,
      abbreviation: newSchool.value.abbreviation,
      province: newSchool.value.province,
      city: newSchool.value.city,
      school_type: newSchool.value.school_type,
      is_active: true,
    });
    ui.success(`${data.name} 已加入学校调研列表。`);
    closeAddSchoolModal();
    await loadSchools();
    schoolQuery.value = data.name;
  } catch (error) {
    ui.error(error?.response?.data?.detail || error?.response?.data?.name?.[0] || "学校添加失败。");
  } finally {
    creatingSchool.value = false;
  }
}

function schoolBadgeText(school) {
  const abbreviation = String(school?.abbreviation || "").trim();
  if (abbreviation) return abbreviation.slice(0, 6).toUpperCase();
  return String(school?.name || "高校").slice(0, 2);
}

function schoolLocation(school) {
  return [school?.province, school?.city].filter(Boolean).join(" / ");
}

function openSchoolActions(school) {
  selectedSchool.value = school;
  actionModalOpen.value = true;
}

function closeActionModal() {
  actionModalOpen.value = false;
}

function closeListModal() {
  listModalOpen.value = false;
}

function buildInitialFormData(raw = {}) {
  const payload = {
    ...defaultFormData.value,
    ...(raw && typeof raw === "object" ? raw : {}),
  };
  return payload;
}

async function startNewSubmission() {
  if (!ensureAuthenticated() || !selectedSchool.value || savingDraft.value) return;
  savingDraft.value = true;
  try {
    const { data } = await api.get("/school-survey-submissions/my-draft/", {
      params: { school: selectedSchool.value.id },
    });
    currentDraft.value = data;
    formData.value = buildInitialFormData(data?.form_data);
    hasUnsavedDraftChanges.value = false;
    lastSavedAt.value = data?.updated_at ? formatClock(data.updated_at) : "";
    actionModalOpen.value = false;
    formModalOpen.value = true;
  } catch (error) {
    ui.error(extractApiError(error, "草稿加载失败。"));
  } finally {
    savingDraft.value = false;
  }
}

async function openSubmittedList() {
  if (!ensureAuthenticated() || !selectedSchool.value) return;
  closeActionModal();
  listModalOpen.value = true;
  await loadSubmissions();
}

async function loadSubmissions() {
  if (!selectedSchool.value) return;
  loadingSubmissions.value = true;
  submissionsError.value = "";
  try {
    const { data } = await api.get("/school-survey-submissions/", {
      params: {
        school: selectedSchool.value.id,
        status: "submitted",
      },
    });
    submissions.value = normalizeListPayload(data);
  } catch (error) {
    const msg = extractApiError(error, "已提交问卷加载失败。");
    submissionsError.value = msg;
    ui.error(msg);
  } finally {
    loadingSubmissions.value = false;
  }
}

function scheduleAutosave() {
  if (!formModalOpen.value || !currentDraft.value?.id) return;
  hasUnsavedDraftChanges.value = true;
  window.clearTimeout(autosaveTimer);
  autosaveTimer = window.setTimeout(() => {
    saveDraftNow({ silent: true });
  }, 1200);
}

async function saveDraftNow(options = {}) {
  if (!currentDraft.value?.id || submitting.value) return true;
  window.clearTimeout(autosaveTimer);
  savingDraft.value = true;
  try {
    const { data } = await api.patch(`/school-survey-submissions/${currentDraft.value.id}/`, {
      form_data: formData.value,
      status: "draft",
    });
    currentDraft.value = data;
    hasUnsavedDraftChanges.value = false;
    lastSavedAt.value = formatClock(data.updated_at || new Date().toISOString());
    if (!options.silent) {
      ui.success("草稿已保存。");
    }
    return true;
  } catch (error) {
    if (!options.silent || options.reportError) {
      ui.error(extractApiError(error, "草稿保存失败。"));
    }
    return false;
  } finally {
    savingDraft.value = false;
  }
}

async function closeFormModal() {
  if (!formModalOpen.value) return;
  const saved = await saveDraftNow({ silent: true, reportError: true });
  if (!saved) {
    const discard = await ui.confirm({
      title: "草稿未能保存",
      message: "当前网络连接或登录状态异常，草稿未能同步到服务器。要强制关闭窗口吗？",
      confirmText: "强制关闭",
      cancelText: "留在当前窗口",
      tone: "danger",
    });
    if (!discard) return;
  }
  formModalOpen.value = false;
}

async function submitQuestionnaire() {
  if (!currentDraft.value?.id || submitting.value) return;
  window.clearTimeout(autosaveTimer);
  submitting.value = true;
  try {
    const captcha = await getCaptchaProof("school_survey_submit");
    const { data } = await api.post(`/school-survey-submissions/${currentDraft.value.id}/submit/`, {
      form_data: formData.value,
      captcha,
    });
    currentDraft.value = null;
    hasUnsavedDraftChanges.value = false;
    formModalOpen.value = false;
    ui.success(`问卷 #${data.id} 已提交。`);
    await loadSchools();
    if (selectedSchool.value?.id) {
      const updated = schools.value.find((item) => item.id === selectedSchool.value.id);
      if (updated) selectedSchool.value = updated;
    }
    if (listModalOpen.value) {
      await loadSubmissions();
    }
  } catch (error) {
    ui.error(captchaErrorMessage(error, "问卷提交失败。"));
  } finally {
    submitting.value = false;
  }
}

async function openSubmissionDetail(item) {
  if (!item?.id || loadingDetailId.value === item.id) return;
  loadingDetailId.value = item.id;
  try {
    const { data } = await api.get(`/school-survey-submissions/${item.id}/`);
    detailSubmission.value = data;
    detailFormData.value = data?.form_data && typeof data.form_data === "object" ? data.form_data : {};
    detailModalOpen.value = true;
  } catch (error) {
    ui.error(extractApiError(error, "问卷详情加载失败。"));
  } finally {
    loadingDetailId.value = null;
  }
}

function closeDetailModal() {
  detailModalOpen.value = false;
  detailSubmission.value = null;
  detailFormData.value = {};
}

useOverlayA11y(() => Boolean(actionModalOpen.value && selectedSchool.value), closeActionModal);
useOverlayA11y(() => Boolean(listModalOpen.value && selectedSchool.value), closeListModal);
useOverlayA11y(() => Boolean(formModalOpen.value), closeFormModal);
useOverlayA11y(() => Boolean(detailModalOpen.value && detailSubmission.value), closeDetailModal);
useOverlayA11y(() => Boolean(addSchoolModalOpen.value), closeAddSchoolModal);

function formatDateTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hour = String(date.getHours()).padStart(2, "0");
  const minute = String(date.getMinutes()).padStart(2, "0");
  return `${year}-${month}-${day} ${hour}:${minute}`;
}

function formatClock(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return `${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
}

onMounted(() => {
  loadSchools();
});

onBeforeUnmount(() => {
  window.clearTimeout(autosaveTimer);
  if (hasUnsavedDraftChanges.value && currentDraft.value?.id && !submitting.value && auth.isAuthenticated) {
    api
      .patch(`/school-survey-submissions/${currentDraft.value.id}/`, {
        form_data: formData.value,
        status: "draft",
      })
      .catch(() => {});
  }
});
</script>

<style scoped>
.school-survey-page {
  width: min(1180px, 100%);
  margin: 0 auto;
  display: grid;
  gap: 18px;
}

.survey-hero {
  padding: clamp(22px, 3vw, 34px);
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: 24px;
}

.kicker {
  margin: 0 0 8px;
  color: var(--ui-primary);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.survey-hero h1,
.modal-head h2,
.form-modal-head h2 {
  margin: 0;
  color: var(--ui-text-highlighted);
  font-family: var(--font-display);
  letter-spacing: 0;
}

.survey-hero h1 {
  font-size: clamp(28px, 4vw, 44px);
  line-height: 1.12;
}

.meta {
  margin: 8px 0 0;
  color: var(--ui-text-muted);
  font-size: 14px;
  line-height: 1.7;
}

.hero-stat {
  min-width: 118px;
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-md);
  padding: 16px;
  background: var(--ui-bg);
  text-align: center;
}

.hero-stat strong {
  display: block;
  color: var(--ui-text-highlighted);
  font-size: 34px;
  line-height: 1;
}

.hero-stat span {
  display: block;
  margin-top: 6px;
  color: var(--ui-text-muted);
  font-size: 13px;
}

.survey-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
}

.search-box {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  border: 1px solid var(--ui-border-accented);
  border-radius: 999px;
  padding: 10px 16px;
  background: var(--ui-bg);
  box-shadow: var(--shadow-sm);
}

.search-icon {
  position: relative;
  width: 16px;
  height: 16px;
  color: var(--ui-text-muted);
  flex: 0 0 auto;
}

.search-icon::before {
  content: "";
  position: absolute;
  inset: 1px 4px 4px 1px;
  border: 2px solid currentColor;
  border-radius: 999px;
}

.search-icon::after {
  content: "";
  position: absolute;
  right: 1px;
  bottom: 1px;
  width: 7px;
  height: 2px;
  border-radius: 999px;
  background: currentColor;
  transform: rotate(45deg);
}

.search-input {
  flex: 1 1 auto;
  min-width: 0;
  border: 0;
  outline: 0;
  background: transparent;
  color: var(--ui-text-highlighted);
  font-size: 16px;
}

.school-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 14px;
}

.school-card {
  width: 100%;
  padding: 16px;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 14px;
  text-align: left;
  color: var(--ui-text-highlighted);
  cursor: pointer;
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease,
    border-color 0.18s ease;
}

.school-card:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--ui-primary) 30%, var(--ui-border));
  box-shadow: var(--card-shadow-hover);
}

.school-logo {
  width: 56px;
  height: 56px;
  border-radius: var(--radius-xl);
  object-fit: cover;
  border: 1px solid var(--ui-border);
  background: var(--ui-bg-muted);
}

.school-logo--fallback {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--ui-primary);
  font-family: var(--font-display);
  font-size: 15px;
  font-weight: 800;
  letter-spacing: 0;
}

.school-card-main {
  min-width: 0;
  display: grid;
  gap: 4px;
}

.school-card-main strong {
  color: var(--ui-text-highlighted);
  font-size: 17px;
  line-height: 1.35;
}

.school-card-main small,
.school-card-meta {
  color: var(--ui-text-muted);
  font-size: 12px;
}

.school-card-meta {
  padding: 5px 8px;
  border-radius: 999px;
  background: var(--ui-bg-elevated);
  white-space: nowrap;
}

.survey-search-clear {
  flex: 0 0 auto;
  width: 22px;
  height: 22px;
  border: 0;
  border-radius: 999px;
  background: color-mix(in srgb, var(--ui-text-muted) 16%, transparent);
  color: var(--ui-text-muted);
  font-size: 15px;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.survey-search-clear:hover {
  background: color-mix(in srgb, var(--ui-text-muted) 26%, transparent);
  color: var(--ui-text-highlighted);
}

.school-grid {
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.school-grid.is-loading {
  opacity: 0.56;
  pointer-events: none;
}

.empty-card {
  padding: 28px;
  color: var(--ui-text-muted);
  text-align: center;
}

.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal, 1200);
  display: grid;
  place-items: center;
  padding: 20px;
  background: color-mix(in srgb, #020617 48%, transparent);
  backdrop-filter: blur(8px);
}

.action-modal,
.list-modal,
.add-school-modal {
  width: min(520px, calc(100vw - 28px));
  max-height: min(82vh, 680px);
  overflow: auto;
  background: var(--ui-bg);
}

.modal-head,
.form-modal-head,
.form-modal-foot {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding: 18px;
  border-bottom: 1px solid var(--ui-border);
}

.modal-head h2,
.form-modal-head h2 {
  font-size: 24px;
}

.icon-close {
  width: 34px;
  height: 34px;
  border: 1px solid var(--ui-border-accented);
  border-radius: 999px;
  background: var(--ui-bg);
  color: var(--ui-text-highlighted);
  font-size: 22px;
  line-height: 1;
  cursor: pointer;
}

.action-list {
  display: grid;
  gap: 12px;
  padding: 18px;
}

.action-choice {
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-md);
  background: var(--ui-bg);
  padding: 16px;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 14px;
  text-align: left;
  color: var(--ui-text-highlighted);
  cursor: pointer;
}

.action-choice:hover {
  border-color: color-mix(in srgb, var(--ui-primary) 34%, var(--ui-border));
}

.choice-mark {
  width: 44px;
  height: 44px;
  border-radius: var(--radius-xl);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--accent-gradient);
  color: var(--ui-text-inverted);
  font-size: 25px;
  font-weight: 700;
}

.choice-mark--soft {
  background: var(--ui-bg-muted);
  color: var(--ui-primary);
}

.action-choice strong,
.submission-row strong {
  color: var(--ui-text-highlighted);
  font-size: 16px;
}

.action-choice small,
.submission-row small {
  display: block;
  margin-top: 4px;
  color: var(--ui-text-muted);
  font-size: 13px;
  line-height: 1.5;
}

.empty-inline {
  padding: 28px 18px;
  color: var(--ui-text-muted);
  text-align: center;
}

.submission-list {
  padding: 12px;
  display: grid;
  gap: 8px;
}

.submission-row {
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-xl);
  background: var(--ui-bg);
  padding: 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  text-align: left;
  color: var(--ui-text-highlighted);
  cursor: pointer;
}

.submission-row:hover {
  border-color: color-mix(in srgb, var(--ui-primary) 30%, var(--ui-border));
}

.submission-author {
  color: var(--ui-text-muted);
  font-size: 13px;
  white-space: nowrap;
}

.add-school-form {
  padding: 18px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.admin-field {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.admin-field--wide,
.add-school-actions {
  grid-column: 1 / -1;
}

.add-school-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  padding-top: 4px;
}

.form-backdrop {
  padding: 18px;
}

.form-modal {
  width: min(1080px, calc(100vw - 28px));
  height: min(90vh, 860px);
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  background: var(--ui-bg);
}

.form-modal-head,
.form-modal-foot {
  background: var(--ui-bg);
}

.form-head-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 0 0 auto;
}

.form-modal-body {
  overflow: auto;
  padding: 18px;
}

.form-modal-foot {
  align-items: center;
  border-top: 1px solid var(--ui-border);
  border-bottom: 0;
}

.form-modal-foot .meta {
  margin: 0;
  margin-right: auto;
}

:deep(.questionnaire-form) {
  display: grid;
  gap: 18px;
}

:deep(.questionnaire-section) {
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-md);
  background: var(--ui-bg);
  overflow: hidden;
}

:deep(.questionnaire-section-head) {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 12px;
  align-items: start;
  padding: 16px;
  border-bottom: 1px solid var(--ui-border);
  background: var(--ui-bg-muted);
}

:deep(.questionnaire-section-head h3) {
  margin: 0;
  color: var(--ui-text-highlighted);
  font-size: 18px;
  letter-spacing: 0;
}

:deep(.section-index) {
  width: 34px;
  height: 34px;
  border-radius: var(--radius-lg);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--ui-bg-accented);
  color: var(--ui-primary);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
}

:deep(.questionnaire-fields) {
  padding: 16px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

:deep(.survey-field) {
  display: grid;
  gap: 8px;
  min-width: 0;
  border: 0;
  margin: 0;
  padding: 0;
}

:deep(.survey-field--wide) {
  grid-column: 1 / -1;
}

:deep(.field-label) {
  color: var(--ui-text-highlighted);
  font-size: 13px;
  font-weight: 700;
}

:deep(.choice-grid) {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

:deep(.choice-pill) {
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  padding: 8px 11px;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  background: var(--ui-bg);
  color: var(--ui-text-highlighted);
  font-size: 13px;
}

:deep(.choice-pill input) {
  margin: 0;
  accent-color: var(--ui-primary);
}

:deep(.matrix-scroll) {
  overflow-x: auto;
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-xl);
  background: var(--ui-bg);
}

:deep(.survey-matrix) {
  width: 100%;
  min-width: 640px;
  border-collapse: collapse;
  font-size: 13px;
}

:deep(.survey-matrix th),
:deep(.survey-matrix td) {
  padding: 10px;
  border-bottom: 1px solid var(--ui-border);
  border-right: 1px solid var(--ui-border);
  text-align: left;
  vertical-align: top;
}

:deep(.survey-matrix tr:last-child th),
:deep(.survey-matrix tr:last-child td) {
  border-bottom: 0;
}

:deep(.survey-matrix th:last-child),
:deep(.survey-matrix td:last-child) {
  border-right: 0;
}

:deep(.survey-matrix thead th) {
  background: var(--ui-bg-muted);
  color: var(--ui-text-highlighted);
  font-weight: 800;
  white-space: nowrap;
}

:deep(.survey-matrix tbody th) {
  width: 170px;
  color: var(--ui-text-highlighted);
  font-weight: 700;
  background: color-mix(in srgb, var(--ui-bg-muted) 70%, transparent);
}

:deep(.matrix-input) {
  min-height: 38px;
  width: 100%;
  min-width: 120px;
  padding: 8px 10px;
}

:deep(.matrix-value) {
  min-width: 120px;
  color: var(--ui-text-highlighted);
  line-height: 1.6;
  white-space: pre-wrap;
}

:deep(.readonly-value) {
  min-height: 42px;
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-lg);
  padding: 10px 12px;
  background: var(--ui-bg-muted);
  color: var(--ui-text-highlighted);
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
}

:deep(.input[readonly]),
:deep(.textarea[readonly]),
:deep(input:disabled) {
  cursor: default;
  color: var(--ui-text-muted);
}

@media (max-width: 760px) {
  .survey-hero {
    grid-template-columns: 1fr;
  }

  .hero-stat {
    width: 100%;
  }

  .survey-toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .school-grid {
    grid-template-columns: 1fr;
  }

  .form-backdrop,
  .modal-backdrop {
    padding: 8px;
  }

  .form-modal {
    width: calc(100vw - 16px);
    height: calc(100dvh - 16px);
  }

  .form-modal-head,
  .form-modal-foot {
    flex-direction: column;
    align-items: stretch;
  }

  .form-head-actions {
    justify-content: space-between;
  }

  :deep(.questionnaire-fields) {
    grid-template-columns: 1fr;
  }

  .submission-row {
    align-items: flex-start;
    flex-direction: column;
  }

  .add-school-form {
    grid-template-columns: 1fr;
  }
}

.school-survey-page {width:min(1224px,100%);margin:auto;display:grid;grid-template-columns:minmax(0,1fr);gap:22px}
.survey-hero {display:block;padding:0;background:none;border:none}
.survey-hero h1 {font-size:clamp(24px,2.3vw,32px);margin-bottom:5px}
.survey-toolbar {display:flex;align-items:center;flex-wrap:wrap;gap:10px}
.survey-toolbar {flex-direction:row;justify-content:flex-start}
.search-box {flex:1;min-width:165px;border-radius:9px;padding:5px 10px;box-shadow:none}
.search-box .field-shell {flex:1;min-width:0}
.search-box :deep(input) {width:100%;font-size:14px}
.school-grid {grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.school-grid .school-card {display:grid;grid-template-columns:42px minmax(0,1fr) auto;padding:16px;gap:12px;white-space:normal;text-align:left;border-radius:12px}
.school-card-main strong {font-size:15px;line-height:1.5;white-space:normal}
.school-card .school-logo {width:42px;height:42px}
.school-card-meta {font-size:12px;white-space:nowrap}
@media(max-width:1050px){.school-grid {grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:680px){.school-grid {grid-template-columns:minmax(0,1fr);gap:9px}.school-grid .school-card {padding:12px}}
</style>
