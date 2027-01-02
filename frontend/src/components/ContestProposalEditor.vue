<template>
  <Transition name="aw-collapse">
    <form v-if="visible" ref="editor" class="card practice-editor" aria-labelledby="proposal-title"
      @submit.prevent="submit">
      <header>
        <div>
          <h2 id="proposal-title" tabindex="-1">
            {{ original.target_entry ? `修改赛事资料 · ${original.proposed_year} ${original.proposed_short_name}` : "新增赛事资料" }}
          </h2>
          <p>审核通过后公开。带 * 的项目必填。收起后可在本页继续填写。</p>
        </div>
        <button type="button" class="btn" :disabled="saving" @click="collapse">收起</button>
      </header>
      <fieldset :disabled="saving">
        <label>赛事年份 *
          <input v-model.number="form.proposed_year" class="input" type="number" min="2000" max="2099" required />
        </label>
        <label>赛事体系 *
          <select v-model="form.proposed_series" class="select" required>
            <option v-for="option in seriesOptions.slice(1)" :key="option.key" :value="option.key">{{ option.name }}</option>
          </select>
        </label>
        <label>赛事类型 *
          <select v-model="form.proposed_stage" class="select" required>
            <option v-for="option in stageOptions.slice(1)" :key="option.key" :value="option.key">{{ option.name }}</option>
          </select>
        </label>
        <label>简称 *
          <input v-model.trim="form.proposed_short_name" class="input" required maxlength="120" placeholder="如 沈阳站" />
        </label>
        <label class="wide">官方名称 *
          <textarea v-model.trim="form.proposed_official_name" class="textarea title" required rows="2" maxlength="500"
            placeholder="按主办方公告填写全称"></textarea>
        </label>
        <label class="wide">官方链接
          <input v-model.trim="form.proposed_official_url" class="input" inputmode="url" maxlength="500"
            placeholder="赛事官网或官方公告网址" />
        </label>
        <label class="mobile-wide">举办日期
          <input :value="form.proposed_event_date" class="input" type="date"
            @input="changeContestDate(form, $event.target.value)" />
        </label>
        <label class="mobile-wide">日期说明
          <input v-model.trim="form.proposed_event_date_text" class="input" maxlength="80"
            aria-describedby="proposal-date-hint" placeholder="跨日时可填完整赛期" />
          <small id="proposal-date-hint">页面优先显示此栏，留空使用举办日期。</small>
        </label>
        <label class="wide">承办方或备注
          <input v-model.trim="form.proposed_organizer" class="input" maxlength="255" placeholder="如 承办高校名称" />
        </label>
        <label class="wide">资料链接和备注
          <textarea v-model="form.proposed_practice_links_text" class="textarea" rows="4"
            aria-describedby="link-format" placeholder="链接名称 https://…"></textarea>
          <small id="link-format">每行一条，名称和网址之间留空格。原始备注可另起一行。</small>
        </label>
        <label class="wide">提交说明
          <textarea v-model="form.reason" class="textarea" rows="4" placeholder="告诉审核员补充了什么、在哪里可以核对"></textarea>
        </label>
      </fieldset>
      <p v-if="error" class="proposal-error" role="alert">{{ error }}</p>
      <footer>
        <button type="submit" class="btn btn-accent" :disabled="saving || (Boolean(original.target_entry) && !dirty)">
          {{ saving ? "提交中…" : "提交审核" }}
        </button>
        <button type="button" class="reset" :disabled="saving || !dirty" @click="reset">
          {{ original.target_entry ? "恢复原内容" : "清空表单" }}
        </button>
        <span v-if="dirty && !saving">尚未提交</span>
      </footer>
    </form>
  </Transition>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref } from "vue";
import { onBeforeRouteUpdate, useRouter } from "vue-router";
import { useUnsavedGuard } from "../composables/useUnsavedGuard";
import { seriesOptions, stageOptions } from "../utils/practiceFilters";
import { changeContestDate, contestDraft, contestSubmission } from "../utils/contestProposal";
import { extractApiError } from "../utils/format";
import { safeScrollIntoView } from "../utils/motion";
import { useUiStore } from "../stores/ui";
import api from "../services/api";

const props = defineProps({ defaults: { type: Object, required: true } });
const ui = useUiStore();
const router = useRouter();
const editor = ref(null);
const visible = ref(false);
const saving = ref(false);
const error = ref("");
const original = ref(null);
const form = ref(null);
let active = true;
let opener;

const dirty = computed(() =>
  Boolean(original.value) && Object.keys(original.value).some(key => original.value[key] !== form.value[key]),
);
const { confirmDiscard } = useUnsavedGuard(dirty, {
  title: "放弃尚未提交的赛事资料？",
  message: "草稿只保留在当前页面。离开后将丢失已填写的内容。",
  cancelText: "继续填写",
});
onBeforeRouteUpdate((to, from) => to.query.tab === from.query.tab || confirmDiscard());
onBeforeUnmount(() => { active = false; });

function collapse() {
  visible.value = false;
  nextTick(() => opener?.isConnected && opener.focus({ preventScroll: true }));
}

async function resume() {
  if (!form.value || !active) return;
  opener = document.activeElement;
  visible.value = true;
  await nextTick();
  editor.value?.querySelector("h2")?.focus({ preventScroll: true });
  safeScrollIntoView(editor.value, { block: "start", behavior: "smooth" });
}

async function open(row = null) {
  if (saving.value) return;
  if (dirty.value) {
    if (original.value.target_entry === (row?.id || null)) return resume();
    const discard = await confirmDiscard({
      title: "切换到另一份投稿？",
      message: "切换后，当前尚未提交的内容会丢失。",
      confirmText: "放弃并切换",
    });
    if (!discard || !active) return;
  }
  original.value = contestDraft(row, props.defaults);
  form.value = { ...original.value };
  error.value = "";
  await resume();
}

async function reset() {
  const editing = original.value.target_entry;
  if (await confirmDiscard({
    title: editing ? "恢复原来的赛事资料？" : "清空本次填写的内容？",
    message: "当前尚未提交的内容会丢失。",
    confirmText: editing ? "恢复" : "清空",
  })) {
    form.value = { ...original.value };
    error.value = "";
  }
}

function clear() {
  visible.value = false;
  original.value = null;
  form.value = null;
  error.value = "";
}

async function submit() {
  if (saving.value || !form.value || (original.value.target_entry && !dirty.value)) return;
  if (!form.value.proposed_short_name.trim() || !form.value.proposed_official_name.trim()) {
    error.value = "请填写简称和官方名称。";
    return;
  }
  saving.value = true;
  error.value = "";
  try {
    const { data } = await api.post("/competition-practice-proposals/", contestSubmission(form.value));
    if (!active) return;
    clear();
    ui.success("已提交审核，可在个人中心的赛事投稿中跟进。", "提交成功", 8000, {
      action: { label: "查看投稿", onClick: () => router.push({ path: "/profile/learning", query: { proposal: data.id } }) },
    });
  } catch (err) {
    error.value = extractApiError(err, "赛事资料暂时无法提交，请稍后再试。");
  } finally {
    saving.value = false;
  }
}

defineExpose({
  open, resume, visible, dirty, saving,
  isEditing: id => original.value?.target_entry === id,
  clear,
});
</script>

<style scoped>
.practice-editor { display: grid; gap: 18px; min-width: 0; padding: clamp(14px, 2vw, 24px); scroll-margin-top: 90px; }
header, footer { display: flex; align-items: center; gap: 14px; }
header { justify-content: space-between; align-items: flex-start; }
header > div { min-width: 0; }
header button { flex: none; }
h2 { font-size: 20px; margin: 0; line-height: 1.4; overflow-wrap: anywhere; }
header p, small, footer span { color: var(--text-soft); font-size: 13px; font-weight: 400; line-height: 1.65; }
header p { margin: 5px 0 0; }
fieldset {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  align-items: start;
  margin: 0;
  padding: 0;
  min-inline-size: 0;
  border: none;
}
label { display: grid; gap: 6px; min-width: 0; font-weight: 600; font-size: 14px; }
.wide { grid-column: span 2; }
.input, .select, .textarea {
  box-sizing: border-box; min-width: 0; max-width: 100%; width: 100%; font-size: 16px; font-weight: 400;
  min-height: 44px; padding: 9px 10px; line-height: 1.5;
}
.title { resize: vertical; }
footer { flex-wrap: wrap; }
footer span { margin-left: auto; }
button { min-height: 40px; }
.reset { background: transparent; border: 0; color: var(--link); font-weight: 600; cursor: pointer; }
.reset:disabled { color: var(--text-soft); cursor: not-allowed; }
.proposal-error { color: var(--text-strong); border-left: 3px solid var(--danger); margin: 0; padding-left: 10px; }
@media (max-width: 1000px) {
  fieldset { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 10px; }
}
@media (max-width: 580px) {
  .mobile-wide { grid-column: span 2; }
  .practice-editor { gap: 14px; }
  h2 { font-size: 18px; }
  footer { gap: 8px; }
}
</style>
