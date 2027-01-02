<template>
  <section class="assistant-admin">
    <p v-if="loadError" role="alert" class="assistant-warning">
      {{ loadError }}
      <button type="button" class="btn btn-mini" :disabled="loading" @click="loadAll">重试</button>
    </p>
    <p v-else-if="loading && !stats" role="status" class="meta">正在读取回答情况和模型配置…</p>
    <AssistantActivity v-if="stats?.totals" :totals="stats.totals" />

    <header class="assistant-admin-head">
      <h2>模型配置</h2>
      <div class="assistant-admin-actions">
        <button class="btn" type="button" :disabled="busy" @click="loadAll">
          {{ loading ? "刷新中…" : "刷新" }}
        </button>
        <button
          v-if="auth.isSuperAdmin && !editorOpen"
          ref="newButton"
          class="btn btn-accent"
          type="button"
          :disabled="busy"
          @click="startCreate"
        >新建配置</button>
      </div>
    </header>

    <form
      v-if="auth.isSuperAdmin && editorOpen"
      ref="editorSectionEl"
      class="assistant-editor"
      aria-labelledby="assistant-editor-title"
      @submit.prevent="saveConfig"
    >
      <div class="assistant-editor-head">
        <h3 id="assistant-editor-title">{{ editingId ? "编辑配置" : "新建配置" }}</h3>
        <button class="btn btn-mini" type="button" :disabled="saving" @click="cancelEdit">取消</button>
      </div>

      <div class="assistant-form-grid">
        <label>
          <span>配置名称</span>
          <input ref="labelInputEl" v-model.trim="form.label" class="input" placeholder="例如校队资料助手" maxlength="80" required />
        </label>
        <label>
          <span>助手名称</span>
          <input v-model.trim="form.assistant_name" class="input" maxlength="80" required />
        </label>
        <label>
          <span>模型服务商</span>
          <select v-model="form.provider" class="select">
            <option value="deepseek">DeepSeek</option>
          </select>
        </label>
        <label>
          <span>模型名称</span>
          <input v-model.trim="form.model_name" class="input" placeholder="例如 deepseek-chat" maxlength="120" required />
        </label>
        <label class="form-span">
          <span>接口地址</span>
          <input v-model.trim="form.base_url" class="input" type="url" maxlength="500" required />
        </label>
        <label class="form-span">
          <span>API Key</span>
          <input v-model.trim="form.api_key_input" class="input" type="password" autocomplete="new-password"
            aria-describedby="assistant-key-help" />
          <small id="assistant-key-help" class="meta">{{ editingId
            ? "留空沿用已有密钥。更换接口域名时请重新填写密钥。"
            : "密钥仅用于模型调用，保存后只显示掩码。" }}</small>
        </label>
      </div>

      <div class="assistant-form-grid assistant-form-grid--compact">
        <label>
          <span>采样温度</span>
          <input v-model.number="form.temperature" class="input" type="number" min="0" max="2" step="any" required />
        </label>
        <label>
          <span>最大输出 Token</span>
          <input v-model.number="form.max_output_tokens" class="input" type="number" min="128" step="1" />
        </label>
        <label>
          <span>超时秒数</span>
          <input v-model.number="form.request_timeout_seconds" class="input" type="number" min="5" max="120" />
        </label>
        <label>
          <span>每日请求上限</span>
          <input v-model.number="form.daily_request_limit" class="input" type="number" min="1" />
        </label>
        <label>
          <span>每日 Token 上限</span>
          <input v-model.number="form.daily_token_limit" class="input" type="number" min="1" />
        </label>
      </div>

      <div class="assistant-switch-row">
        <label class="switch-line">
          <input v-model="form.is_enabled" type="checkbox" />
          <span>启用该配置</span>
        </label>
        <label class="switch-line">
          <input v-model="form.is_default" type="checkbox" />
          <span>设为默认配置</span>
        </label>
        <label class="switch-line">
          <input v-model="form.show_launcher" type="checkbox" />
          <span>显示站内助手入口</span>
        </label>
      </div>

      <label>
        <span>欢迎语</span>
        <textarea v-model="form.welcome_message" class="textarea" placeholder="留空使用默认欢迎语"></textarea>
      </label>
      <label>
        <span>入口提示语</span>
        <textarea v-model="form.teaser_message" class="textarea" placeholder="留空使用默认提示"></textarea>
      </label>
      <label>
        <span>推荐问题</span>
        <textarea v-model="suggestedQuestionsText" class="textarea" placeholder="每行一个，最多 6 个"></textarea>
      </label>
      <label>
        <span>系统提示词</span>
        <textarea v-model="form.system_prompt" class="textarea assistant-textarea" placeholder="留空使用内置提示"></textarea>
      </label>

      <p v-if="saveError" role="alert" class="assistant-warning">{{ saveError }}</p>
      <div class="assistant-editor-actions">
        <button class="btn" type="button" :disabled="saving" @click="cancelEdit">取消</button>
        <button class="btn btn-accent" type="submit" :disabled="busy">
          {{ saving ? "保存中…" : editingId ? "保存配置" : "创建配置" }}
        </button>
      </div>
    </form>

    <section class="assistant-config-list" :aria-busy="loading">
      <article v-for="item in configs" :key="item.id" class="assistant-config card">
        <div class="assistant-config-top">
          <div>
            <div class="assistant-config-title-row">
              <h3>{{ item.label }}</h3>
              <span v-if="item.is_default" class="pill">默认</span>
              <span v-if="!item.is_enabled" class="pill pill--muted">停用</span>
            </div>
            <p class="meta">{{ item.assistant_name }} · {{ item.provider_label }} · {{ item.model_name }}</p>
          </div>
          <div v-if="auth.isSuperAdmin" v-show="!editorOpen" class="assistant-config-actions">
            <button class="btn btn-mini" type="button" :disabled="busy" @click="startEdit(item, $event)">编辑</button>
            <button
              class="btn btn-mini"
              type="button"
              :disabled="item.is_default || busy"
              @click="setDefault(item)"
            >
              {{ settingDefaultId === item.id ? "切换中..." : "设为默认" }}
            </button>
            <button
              class="btn btn-mini"
              type="button"
              :disabled="busy"
              @click="testConnection(item)"
            >
              {{ testingId === item.id ? "测试中..." : "测试连接" }}
            </button>
          </div>
        </div>

        <div v-if="usageById.get(item.id)?.day_requests != null" class="assistant-budget">
          <strong>{{ stats.budget_day }} 已占用</strong>
          <span>请求 {{ usageById.get(item.id).day_requests }} / {{ item.daily_request_limit }}</span>
          <span>Token {{ usageById.get(item.id).day_tokens.toLocaleString("zh-CN") }} / {{ item.daily_token_limit.toLocaleString("zh-CN") }}</span>
        </div>

        <div class="assistant-config-grid">
          <div>
            <span class="assistant-config-label">助手入口</span>
            <strong>{{ item.show_launcher ? "显示" : "隐藏" }}</strong>
          </div>
          <div>
            <span class="assistant-config-label">API Key</span>
            <strong>{{ item.has_api_key ? item.api_key_masked : "未配置" }}</strong>
          </div>
          <div>
            <span class="assistant-config-label">最近连接测试</span>
            <strong>{{ formatTestStatus(item) }}</strong>
          </div>
        </div>

        <details class="assistant-details">
          <summary>配置详情与近 7 天用量{{ auth.isSuperAdmin && !editorOpen ? " · 更多操作" : "" }}</summary>
          <p v-if="usageById.has(item.id)">
            近 7 天收到 {{ usageById.get(item.id).last_7d_requests }} 次请求，记录 {{ usageById.get(item.id).last_7d_tokens }} Token。
            近 24 小时响应成功 {{ usageById.get(item.id).last_24h_success }} / {{ usageById.get(item.id).last_24h_requests }} 次。
          </p>
          <p>接口地址　{{ item.base_url }}</p>
          <p>采样温度 {{ item.temperature }}　最大输出 {{ item.max_output_tokens }} Token　超时 {{ item.request_timeout_seconds }} 秒</p>
          <p>最后修改　{{ formatDateTime(item.updated_at) }}</p>
          <p v-if="item.last_test_message">最近测试结果　{{ item.last_test_message }}</p>
          <p>入口提示　{{ item.teaser_message || "使用默认值" }}</p>
          <p>推荐问题　{{ (item.suggested_questions || []).join(" / ") || "未设置" }}</p>
          <button
            v-if="auth.isSuperAdmin && !editorOpen"
            class="btn btn-mini btn-danger"
            type="button"
            :disabled="busy"
            @click="removeConfig(item)"
          >{{ deletingId === item.id ? "删除中…" : "删除配置" }}</button>
        </details>
      </article>

      <p v-if="!configs.length && !loading && !loadError" class="meta">
        {{ auth.isSuperAdmin ? "还没有模型配置，点击「新建配置」开始设置。" : "还没有模型配置，请联系超级管理员。" }}
      </p>
      <nav v-if="page > 1 || hasNext" class="assistant-admin-actions" aria-label="模型配置分页">
        <button type="button" class="btn" :disabled="page <= 1 || busy || editorOpen" @click="loadPage(page - 1)">上一页</button>
        <span>第 {{ page }} 页</span>
        <button type="button" class="btn" :disabled="!hasNext || busy || editorOpen" @click="loadPage(page + 1)">下一页</button>
      </nav>
    </section>
  </section>
</template>

<script setup>
import { extractApiError as getErrorText } from "../../utils/format";
import { computed, nextTick, onMounted, reactive, ref } from "vue";

import AssistantActivity from "./AssistantActivity.vue";
import { useUnsavedGuard } from "../../composables/useUnsavedGuard";
import { safeScrollIntoView } from "../../utils/motion";

import api from "../../services/api";
import { useAuthStore } from "../../stores/auth";
import { useUiStore } from "../../stores/ui";

const auth = useAuthStore();
const ui = useUiStore();

const loading = ref(false);
const saving = ref(false);
const editingId = ref(null);
const editorSectionEl = ref(null);
const labelInputEl = ref(null);
const settingDefaultId = ref(null);
const testingId = ref(null);
const deletingId = ref(null);
const configs = ref([]);
const stats = ref(null);
const usageById = computed(() => new Map((stats.value?.per_config || []).map((row) => [row.id, row])));
const loadError = ref("");
const saveError = ref("");
const page = ref(1);
const hasNext = ref(false);
const editorOpen = ref(false);
const newButton = ref(null);
const busy = computed(() => Boolean(
  loading.value || saving.value || settingDefaultId.value || deletingId.value || testingId.value
));
let returnFocus = null;
let initialForm = "";

const defaults = {
  label: "",
  assistant_name: "AlgoWiki 助手",
  provider: "deepseek",
  base_url: "https://api.deepseek.com",
  model_name: "deepseek-chat",
  api_key_input: "",
  is_enabled: true,
  is_default: false,
  show_launcher: true,
  temperature: 0.3,
  max_output_tokens: 1024,
  request_timeout_seconds: 30,
  welcome_message: "",
  teaser_message: "",
  system_prompt: "",
  daily_request_limit: 100,
  daily_token_limit: 200000,
};
const form = reactive({ ...defaults });
const suggestedQuestionsText = ref("");
const snapshot = () => JSON.stringify([form, suggestedQuestionsText.value]);
const { confirmDiscard } = useUnsavedGuard(() => editorOpen.value && snapshot() !== initialForm, {
  title: "放弃配置修改？",
  message: "这次填写的配置还没有保存，离开后将丢失。",
});

async function showEditor() {
  initialForm = snapshot();
  editorOpen.value = true;
  await nextTick();
  safeScrollIntoView(editorSectionEl.value, { block: "start" });
  labelInputEl.value?.focus({ preventScroll: true });
}

function closeEditor() {
  editorOpen.value = false;
  editingId.value = null;
  saveError.value = "";
  Object.assign(form, defaults);
  suggestedQuestionsText.value = "";
  initialForm = "";
}

async function focusTrigger() {
  await nextTick();
  const button = returnFocus?.isConnected ? returnFocus : newButton.value;
  returnFocus = null;
  button?.focus();
}

async function cancelEdit() {
  if (saving.value || !(await confirmDiscard({ confirmText: "放弃修改" }))) return;
  closeEditor();
  await focusTrigger();
}

function startCreate() {
  if (busy.value || editorOpen.value) return;
  showEditor();
}

function startEdit(item, event) {
  if (busy.value || editorOpen.value) return;
  returnFocus = event.currentTarget;
  editingId.value = item.id;
  for (const key of Object.keys(defaults)) {
    form[key] = key === "api_key_input" ? "" : item[key] ?? defaults[key];
  }
  suggestedQuestionsText.value = (item.suggested_questions || []).join("\n");
  showEditor();
}

function buildPayload() {
  return {
    label: form.label.trim(),
    assistant_name: form.assistant_name.trim(),
    provider: form.provider,
    base_url: form.base_url.trim(),
    model_name: form.model_name.trim(),
    api_key_input: form.api_key_input.trim(),
    is_enabled: Boolean(form.is_enabled),
    is_default: Boolean(form.is_default),
    show_launcher: Boolean(form.show_launcher),
    temperature: Number(form.temperature || 0),
    max_output_tokens: Number(form.max_output_tokens || 0),
    request_timeout_seconds: Number(form.request_timeout_seconds || 0),
    welcome_message: form.welcome_message,
    teaser_message: form.teaser_message,
    suggested_questions: suggestedQuestionsText.value
      .split(/\r?\n/)
      .map((item) => item.trim())
      .filter(Boolean)
      .slice(0, 6),
    system_prompt: form.system_prompt,
    daily_request_limit: Number(form.daily_request_limit || 0),
    daily_token_limit: Number(form.daily_token_limit || 0),
  };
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

function formatTestStatus(item) {
  if (!item.last_tested_at) return "未测试";
  return item.last_test_success ? `成功 · ${formatDateTime(item.last_tested_at)}` : `失败 · ${formatDateTime(item.last_tested_at)}`;
}

async function loadPage(target) {
  if (loading.value) return;
  loading.value = true;
  loadError.value = "";
  try {
    const [configResponse, statsResponse] = await Promise.all([
      api.get("/assistant-configs/", { params: { page: target } }),
      api.get("/assistant-configs/stats/"),
    ]);
    const data = configResponse.data;
    const items = Array.isArray(data) ? data : data?.results;
    if (!Array.isArray(items) || !statsResponse.data?.totals) throw new Error("Invalid response");
    configs.value = items;
    hasNext.value = Boolean(data?.next);
    page.value = target;
    stats.value = statsResponse.data;
  } catch {
    loadError.value = stats.value
      ? "刷新失败。下方仍是上次读取的配置和统计。"
      : "暂时无法读取配置和统计，请稍后重试。";
  } finally {
    loading.value = false;
  }
}

function loadAll() {
  return loadPage(page.value);
}

async function saveConfig() {
  if (busy.value || !editorOpen.value) return;
  saveError.value = "";
  saving.value = true;
  try {
    const payload = buildPayload();
    const target = editingId.value ? page.value : 1;
    if (editingId.value) {
      await api.patch(`/assistant-configs/${editingId.value}/`, payload);
      ui.success("AI 配置已更新");
    } else {
      await api.post("/assistant-configs/", payload);
      ui.success("AI 配置已创建");
    }
    closeEditor();
    await loadPage(target);
  } catch (error) {
    saveError.value = getErrorText(error, "保存失败，已保留填写内容。");
  } finally {
    saving.value = false;
    if (!editorOpen.value) await focusTrigger();
  }
}

async function setDefault(item) {
  if (busy.value || editorOpen.value) return;
  settingDefaultId.value = item.id;
  try {
    await api.post(`/assistant-configs/${item.id}/set-default/`);
    ui.success("默认模型配置已切换");
    await loadAll();
  } catch (error) {
    ui.error(getErrorText(error, "切换默认配置失败"));
  } finally {
    settingDefaultId.value = null;
  }
}

async function testConnection(item) {
  if (busy.value || editorOpen.value) return;
  const confirmed = await ui.confirm({
    title: "向模型发送连接测试？",
    message: "将向「" + item.label + "」配置的服务商发送一次固定测试消息，可能产生费用。不会附带学生对话。",
    confirmText: "发送测试",
    cancelText: "取消",
  });
  if (!confirmed || busy.value || editorOpen.value) return;
  testingId.value = item.id;
  try {
    const { data } = await api.post(`/assistant-configs/${item.id}/test-connection/`);
    ui.success(data?.detail || "连接测试成功");
    await loadAll();
  } catch (error) {
    ui.error(getErrorText(error, "连接测试失败"));
    await loadAll();
  } finally {
    testingId.value = null;
  }
}

async function removeConfig(item) {
  if (busy.value || editorOpen.value) return;
  const confirmed = await ui.confirm({
    title: `确认删除 AI 配置「${item.label}」`,
    message: item.is_default
      ? "当前配置正被设为默认助手，删除后站内 AI 助手可能暂时不可用。"
      : "删除后将无法继续使用该模型配置。",
    confirmText: "确认删除",
    cancelText: "取消",
    danger: true,
  });
  if (!confirmed || busy.value || editorOpen.value) return;
  deletingId.value = item.id;
  try {
    await api.delete(`/assistant-configs/${item.id}/`);
    ui.success("AI 配置已删除");
    await loadPage(configs.value.length === 1 ? Math.max(1, page.value - 1) : page.value);
  } catch (error) {
    ui.error(getErrorText(error, "删除 AI 配置失败"));
  } finally {
    deletingId.value = null;
  }
}

onMounted(() => {
  loadAll();
});
</script>

<style scoped>
.assistant-admin, .assistant-config-list {
  min-width: 0;
  display: grid;
  gap: 14px;
}

.assistant-admin-head,
.assistant-editor-head,
.assistant-config-top,
.assistant-admin-actions,
.assistant-config-actions,
.assistant-editor-actions,
.assistant-switch-row,
.assistant-config-title-row,
.assistant-budget {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}

.assistant-admin-head,
.assistant-editor-head,
.assistant-config-top {
  justify-content: space-between;
}

.assistant-admin-head {
  padding-top: 14px;
  border-top: 1px solid var(--hairline);
}

h2, h3, p {
  margin: 0;
  overflow-wrap: anywhere;
}

h2 { font-size: 1.05rem; }
h3 { font-size: 1rem; }

.assistant-editor-actions { justify-content: flex-end; }

.assistant-config-grid, .assistant-form-grid {
  display: grid;
  gap: 12px;
}

.assistant-editor,
.assistant-config {
  padding: 16px;
  display: grid;
  gap: 14px;
  min-width: 0;
  border: 1px solid var(--hairline-strong);
  border-radius: var(--radius-sm);
  box-shadow: none;
  overflow-wrap: anywhere;
}

.assistant-config-top p, .assistant-details p {
  margin-top: 6px;
  font-size: 0.85rem;
}

.assistant-editor {
  scroll-margin-top: 95px;
  background: var(--surface-soft);
}

.assistant-form-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.assistant-form-grid--compact { grid-template-columns: repeat(5, minmax(0, 1fr)); }

.assistant-form-grid label, .assistant-editor > label {
  display: grid;
  min-width: 0;
  gap: 6px;
  font-size: 0.875rem;
}

.assistant-form-grid label span,
.assistant-config-label,
.assistant-details {
  color: var(--text-soft);
  font-size: 0.84rem;
}

.form-span { grid-column: 1 / -1; }
.assistant-textarea { min-height: 140px; }

.assistant-config-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  font-size: 0.9rem;
}

.assistant-config-grid > div {
  display: grid;
  align-content: start;
  gap: 4px;
}

.assistant-config-actions .btn-mini { min-height: 34px; }
.assistant-config-title-row .pill { font-size: 0.8rem; }
.assistant-details summary { cursor: pointer; line-height: 2; }
.assistant-details button { margin-top: 14px; }

.assistant-budget {
  background: var(--surface-soft);
  padding: 10px 12px;
  gap: 4px 18px;
  border-radius: var(--radius-sm);
  font-size: 0.86rem;
  font-variant-numeric: tabular-nums;
}

.pill--muted {
  background: color-mix(in srgb, var(--text-soft) 16%, transparent);
}

.assistant-warning {
  padding: 10px;
  border-left: 3px solid var(--danger);
  background: var(--surface-soft);
}

@media (max-width: 980px) {
  .assistant-config-grid, .assistant-form-grid--compact {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .assistant-admin { gap: 10px; }
  .assistant-editor, .assistant-config { padding: 12px; }
  .assistant-config-grid, .assistant-form-grid { grid-template-columns: 1fr; }
  .assistant-config-grid > div { grid-template-columns: 1fr 1.4fr; }
  .assistant-config-actions { gap: 6px; }
  .assistant-budget { display: grid; }
}
</style>
