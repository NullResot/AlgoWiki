<template>
  <section class="ai-moderation">
    <header class="manager-head">
      <div>
        <strong>{{ editing ? "审核设置" : "自动审核" }}</strong>
        <span v-if="configReady" class="status-pill" :class="{ 'status-pill--on': enabled }">
          {{ enabled ? "已启用" : "未启用" }}
        </span>
      </div>
      <div v-if="!editing" class="head-actions">
        <button class="btn btn-mini" type="button" :disabled="loading" @click="loadAll">
          {{ loading ? "刷新中…" : "刷新" }}
        </button>
        <button ref="settingsButton" class="btn btn-mini btn-accent" type="button"
          :disabled="!configReady || loading" @click="openSettings">审核设置</button>
      </div>
      <div v-else class="head-actions">
        <button class="btn btn-mini" type="button" :disabled="busy" @click="cancelEdit">返回记录</button>
        <button class="btn btn-mini btn-accent" type="button" :disabled="busy || !dirty" @click="saveConfig">
          {{ saving ? "保存中…" : "保存修改" }}
        </button>
      </div>
    </header>
    <p v-if="configError" role="alert" class="feedback">{{ configError }}</p>
    <ModerationActivity v-show="!editing" ref="activity" />

    <section v-if="editing" class="config-grid">
      <article class="panel">
        <div class="panel-title">
          <h3 ref="editorTitle" tabindex="-1">基础开关</h3>
          <span :class="['status-pill', form.is_enabled ? 'status-pill--on' : '']">
            {{ form.is_enabled ? "已启用" : "未启用" }}
          </span>
        </div>
        <p class="hint">全局启用、模型、API Key 和用量限制仅超级管理员可修改。</p>

        <div class="switch-list">
          <label class="switch-line">
            <input v-model="form.is_enabled" type="checkbox" :disabled="!auth.isSuperAdmin" />
            <span>启用 AI 自动审核</span>
          </label>
          <label class="switch-line">
            <input v-model="form.comment_enabled" type="checkbox" />
            <span>审核评论</span>
          </label>
          <label class="switch-line">
            <input v-model="form.ticket_enabled" type="checkbox" />
            <span>审核工单</span>
          </label>
          <label class="switch-line">
            <input v-model="form.moment_enabled" type="checkbox" />
            <span>审核动态</span>
          </label>
          <label class="switch-line">
            <input v-model="form.moment_comment_enabled" type="checkbox" />
            <span>审核动态评论</span>
          </label>
        </div>

        <div class="form-grid">
          <label>
            <span>配置名称</span>
            <input v-model.trim="form.label" class="input" />
          </label>
          <label>
            <span>疑似内容</span>
            <select v-model="form.suspicious_action" class="select">
              <option value="pending">保留人工审核</option>
              <option value="approve">直接通过</option>
              <option value="reject">直接驳回</option>
            </select>
          </label>
        </div>
        <p class="hint">服务异常时内容保持待审，系统会重试。进程中断且无法确认结果的任务转人工复核。</p>
      </article>

      <article class="panel">
        <div class="panel-title">
          <h3>模型配置</h3>
          <span class="status-pill">{{ form.has_api_key ? "已配置 Key" : "未配置 Key" }}</span>
        </div>
        <p v-if="!auth.isSuperAdmin" class="hint">普通管理员可查看模型信息，不能修改模型、接口地址或密钥。</p>
        <button v-else class="btn btn-mini" type="button"
          :disabled="busy || dirty || !form.has_api_key" @click="testConnection">
          {{ testing ? "测试中…" : "测试已保存的连接" }}
        </button>
        <p v-if="auth.isSuperAdmin && dirty" class="hint">保存修改后可测试连接。</p>

        <div class="form-grid">
          <label>
            <span>提供商</span>
            <select v-model="form.provider" class="select" :disabled="!auth.isSuperAdmin">
              <option value="deepseek">DeepSeek</option>
            </select>
          </label>
          <label>
            <span>模型</span>
            <input v-model.trim="form.model_name" class="input" :disabled="!auth.isSuperAdmin" />
          </label>
          <label class="span-2">
            <span>Base URL</span>
            <input v-model.trim="form.base_url" class="input" :disabled="!auth.isSuperAdmin" />
          </label>
          <label class="span-2">
            <span>API Key</span>
            <input
              v-model.trim="form.api_key_input"
              class="input"
              type="password"
              autocomplete="new-password"
              :disabled="!auth.isSuperAdmin"
              :placeholder="form.has_api_key ? '已保存，输入新值才会覆盖' : '请输入 API Key'"
            />
          </label>
          <label>
            <span>采样温度</span>
            <input v-model.number="form.temperature" class="input" type="number" step="0.1" min="0" max="2" :disabled="!auth.isSuperAdmin" />
          </label>
          <label>
            <span>最大输出 Token</span>
            <input v-model.number="form.max_output_tokens" class="input" type="number" min="128" max="4096" :disabled="!auth.isSuperAdmin" />
          </label>
          <label>
            <span>超时秒数</span>
            <input v-model.number="form.request_timeout_seconds" class="input" type="number" min="5" max="120" :disabled="!auth.isSuperAdmin" />
          </label>
          <label>
            <span>输入截断字数</span>
            <input v-model.number="form.max_input_chars" class="input" type="number" min="500" max="20000" />
          </label>
          <label>
            <span>每日请求上限（0 不限）</span>
            <input v-model.number="form.daily_request_limit" class="input" type="number" min="0" :disabled="!auth.isSuperAdmin" />
          </label>
          <label>
            <span>每日 Token 上限（0 不限）</span>
            <input v-model.number="form.daily_token_limit" class="input" type="number" min="0" :disabled="!auth.isSuperAdmin" />
          </label>
        </div>
      </article>

      <article class="panel panel-wide">
        <div class="panel-title">
          <h3>审核规则</h3>
          <span class="status-pill">管理员可改</span>
        </div>
        <div class="rules-grid">
          <label>
            <span>白名单关键词</span>
            <textarea v-model="whitelistText" class="textarea" placeholder="每行一个。命中后直接通过。"></textarea>
          </label>
          <label>
            <span>黑名单关键词</span>
            <textarea v-model="blacklistText" class="textarea" placeholder="每行一个。命中后直接驳回。"></textarea>
          </label>
          <label>
            <span>禁止域名</span>
            <textarea v-model="blockedDomainsText" class="textarea" placeholder="例如 example.com，每行一个。"></textarea>
          </label>
          <label>
            <span>补充规则</span>
            <textarea v-model="form.supplemental_rules" class="textarea textarea-tall" placeholder="写给 AI 的站内审核规则，例如禁止广告、禁止无关内容、哪些内容必须人工复核。"></textarea>
          </label>
        </div>

        <div class="form-grid form-grid-bottom">
          <label>
            <span>新用户严格天数</span>
            <input v-model.number="form.new_user_strict_days" class="input" type="number" min="0" />
          </label>
          <label>
            <span>低提交数阈值</span>
            <input v-model.number="form.new_user_strict_max_items" class="input" type="number" min="0" />
          </label>
          <label class="span-2">
            <span>驳回通知模板</span>
            <input v-model.trim="form.reject_notice_template" class="input" placeholder="支持 {reason} 占位符" />
          </label>
        </div>

        <div class="switch-list switch-list-inline">
          <label class="switch-line">
            <input v-model="form.auto_approve_safe" type="checkbox" />
            <span>安全内容自动通过</span>
          </label>
          <label class="switch-line">
            <input v-model="form.auto_reject_unsafe" type="checkbox" />
            <span>违规内容自动驳回</span>
          </label>
        </div>
      </article>
    </section>

    <footer v-if="editing" class="head-actions editor-foot">
      <button type="button" class="btn" :disabled="busy" @click="cancelEdit">取消</button>
      <button type="button" class="btn btn-accent" :disabled="busy || !dirty" @click="saveConfig">
        {{ saving ? "保存中…" : "保存修改" }}
      </button>
    </footer>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref } from "vue";
import { extractApiError as getErrorText } from "../../utils/format";
import { changedSettings } from "../../utils/moderationActivity";
import { useUnsavedGuard } from "../../composables/useUnsavedGuard";
import { goToReadingTarget } from "../../utils/motion";
import ModerationActivity from "./ModerationActivity.vue";
import api from "../../services/api";
import { useAuthStore } from "../../stores/auth";
import { useUiStore } from "../../stores/ui";

const auth = useAuthStore();
const ui = useUiStore();
const activity = ref(null);
const settingsButton = ref(null);
const editorTitle = ref(null);
const editing = ref(false);
const configReady = ref(false);
const configError = ref("");
const saved = ref(null);
const initial = ref({});
const enabled = computed(() => Boolean(saved.value?.is_enabled));
const loading = ref(false);
const saving = ref(false);
const testing = ref(false);
const busy = computed(() => saving.value || testing.value || loading.value);
const dirty = computed(() => editing.value && Object.keys(changedSettings(initial.value, buildPayload())).length > 0);
const { confirmDiscard } = useUnsavedGuard(dirty, {
  title: "放弃审核设置修改？",
  message: "这次填写的开关和规则尚未保存。",
});

const form = reactive({
  id: null,
  label: "默认 AI 审核配置",
  provider: "deepseek",
  base_url: "https://api.deepseek.com",
  model_name: "deepseek-chat",
  has_api_key: false,
  api_key_input: "",
  is_enabled: false,
  comment_enabled: true,
  ticket_enabled: true,
  moment_enabled: true,
  moment_comment_enabled: true,
  auto_approve_safe: true,
  auto_reject_unsafe: true,
  suspicious_action: "pending",
  temperature: 0,
  max_output_tokens: 512,
  request_timeout_seconds: 20,
  daily_request_limit: 0,
  daily_token_limit: 0,
  max_input_chars: 4000,
  new_user_strict_days: 7,
  new_user_strict_max_items: 3,
  supplemental_rules: "",
  reject_notice_template: "内容未通过 AI 审核：{reason}。请修改后重新提交。",
});

const whitelistText = ref("");
const blacklistText = ref("");
const blockedDomainsText = ref("");

function listToText(value) {
  return Array.isArray(value) ? value.join("\n") : "";
}

function textToList(value) {
  return String(value || "")
    .split(/\r?\n/)
    .map((item) => item.trim())
    .filter(Boolean)
    .slice(0, 200);
}

function applyConfig(data) {
  form.id = data.id;
  form.label = data.label || "默认 AI 审核配置";
  form.provider = data.provider || "deepseek";
  form.base_url = data.base_url || "https://api.deepseek.com";
  form.model_name = data.model_name || "deepseek-chat";
  form.has_api_key = Boolean(data.has_api_key);
  form.api_key_input = "";
  form.is_enabled = Boolean(data.is_enabled);
  form.comment_enabled = Boolean(data.comment_enabled);
  form.ticket_enabled = Boolean(data.ticket_enabled);
  form.moment_enabled = Boolean(data.moment_enabled);
  form.moment_comment_enabled = Boolean(data.moment_comment_enabled);
  form.auto_approve_safe = Boolean(data.auto_approve_safe);
  form.auto_reject_unsafe = Boolean(data.auto_reject_unsafe);
  form.suspicious_action = data.suspicious_action || "pending";
  form.temperature = Number(data.temperature ?? 0);
  form.max_output_tokens = Number(data.max_output_tokens || 512);
  form.request_timeout_seconds = Number(data.request_timeout_seconds || 20);
  form.daily_request_limit = Number(data.daily_request_limit || 0);
  form.daily_token_limit = Number(data.daily_token_limit || 0);
  form.max_input_chars = Number(data.max_input_chars || 4000);
  form.new_user_strict_days = Number(data.new_user_strict_days ?? 7);
  form.new_user_strict_max_items = Number(data.new_user_strict_max_items ?? 3);
  form.supplemental_rules = data.supplemental_rules || "";
  form.reject_notice_template = data.reject_notice_template || "内容未通过 AI 审核：{reason}。请修改后重新提交。";
  whitelistText.value = listToText(data.whitelist_keywords);
  blacklistText.value = listToText(data.blacklist_keywords);
  blockedDomainsText.value = listToText(data.blocked_domains);
}

function buildPayload() {
  const payload = {
    label: form.label,
    comment_enabled: form.comment_enabled,
    ticket_enabled: form.ticket_enabled,
    moment_enabled: form.moment_enabled,
    moment_comment_enabled: form.moment_comment_enabled,
    auto_approve_safe: form.auto_approve_safe,
    auto_reject_unsafe: form.auto_reject_unsafe,
    suspicious_action: form.suspicious_action,
    max_input_chars: Number(form.max_input_chars || 4000),
    new_user_strict_days: Number(form.new_user_strict_days || 0),
    new_user_strict_max_items: Number(form.new_user_strict_max_items || 0),
    whitelist_keywords: textToList(whitelistText.value),
    blacklist_keywords: textToList(blacklistText.value),
    blocked_domains: textToList(blockedDomainsText.value),
    supplemental_rules: form.supplemental_rules,
    reject_notice_template: form.reject_notice_template,
  };
  if (auth.isSuperAdmin) {
    Object.assign(payload, {
      provider: form.provider,
      base_url: form.base_url,
      model_name: form.model_name,
      api_key_input: form.api_key_input,
      is_enabled: form.is_enabled,
      temperature: Number(form.temperature || 0),
      max_output_tokens: Number(form.max_output_tokens || 512),
      request_timeout_seconds: Number(form.request_timeout_seconds || 20),
      daily_request_limit: Number(form.daily_request_limit || 0),
      daily_token_limit: Number(form.daily_token_limit || 0),
    });
  }
  return payload;
}

async function loadConfig() {
  configError.value = "";
  try {
    const { data } = await api.get("/ai-moderation-configs/current/");
    saved.value = data;
    configReady.value = true;
  } catch (error) {
    configReady.value = false;
    configError.value = getErrorText(error, "审核设置加载失败，请刷新后再试。");
  }
}

async function loadAll() {
  if (busy.value || editing.value) return;
  loading.value = true;
  try {
    await Promise.all([loadConfig(), activity.value.reload()]);
  } finally {
    loading.value = false;
  }
}

async function openSettings() {
  if (busy.value || !configReady.value) return;
  applyConfig(saved.value);
  initial.value = buildPayload();
  editing.value = true;
  await nextTick();
  goToReadingTarget(editorTitle.value);
}

async function showRecords() {
  editing.value = false;
  form.api_key_input = "";
  configError.value = "";
  initial.value = {};
  await nextTick();
  settingsButton.value?.focus();
}

async function cancelEdit() {
  if (busy.value || !(await confirmDiscard({ confirmText: "放弃修改" }))) return;
  await showRecords();
}

async function saveConfig() {
  if (busy.value || !dirty.value) return;
  saving.value = true;
  configError.value = "";
  try {
    const patch = changedSettings(initial.value, buildPayload());
    const { data } = await api.patch("/ai-moderation-configs/current/", patch);
    saved.value = data;
    ui.success("审核设置已保存");
  } catch (error) {
    configError.value = getErrorText(error, "保存失败，已保留填写内容。");
    ui.error(configError.value);
    return;
  } finally {
    saving.value = false;
  }
  await showRecords();
  await activity.value?.reload();
}

async function testConnection() {
  if (busy.value || !auth.isSuperAdmin || dirty.value) return;
  const confirmed = await ui.confirm({
    title: "测试已保存的连接？",
    message: "将向模型服务商发送一次固定的测试内容，可能产生费用。不会附带学生投稿。",
    confirmText: "发送测试",
    cancelText: "取消",
  });
  if (!confirmed || busy.value || !editing.value || dirty.value) return;
  testing.value = true;
  try {
    const { data } = await api.post("/ai-moderation-configs/test-connection/");
    ui.success(data?.detail || "AI 审核连接测试成功");
  } catch (error) {
    ui.error(getErrorText(error, "AI 审核连接测试失败"));
  } finally {
    testing.value = false;
  }
}

onMounted(async () => {
  loading.value = true;
  await loadConfig();
  loading.value = false;
});
</script>

<style scoped>
.ai-moderation {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  min-width: 0;
  overflow-wrap: anywhere;
  gap: 16px;
}

.manager-head, .panel-title, .head-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.manager-head {
  border-bottom: 1px solid var(--hairline);
  padding-bottom: 12px;
}

.manager-head strong { margin-right: 8px; }
.panel h3 { margin: 0; scroll-margin-top: 96px; }
.head-actions, .editor-foot { justify-content: flex-end; }

.feedback {
  color: var(--text);
  background: var(--surface-soft);
  border-left: 3px solid var(--danger);
  padding: 10px;
  margin: 0;
}

.config-grid, .form-grid, .rules-grid {
  min-width: 0;
  display: grid;
  gap: 12px;
}

.config-grid {
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
}

.panel-wide {
  grid-column: 1 / -1;
}

.panel {
  min-width: 0;
  border: 1px solid var(--hairline);
  border-radius: var(--radius-sm);
  background: var(--surface-strong);
  padding: 16px;
}
.panel-title { margin-bottom: 12px; }

.hint {
  color: var(--text-soft);
  margin: 8px 0 14px;
  font-size: 13px;
}

.status-pill {
  border-radius: 999px;
  background: var(--surface);
  color: var(--text-soft);
  font-size: 12px;
  font-weight: 700;
  padding: 5px 9px;
}

.status-pill--on {
  background: color-mix(in srgb, var(--accent) 14%, var(--surface));
  color: var(--accent);
}

.switch-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 14px;
}

.switch-list-inline {
  flex-direction: row;
  flex-wrap: wrap;
  margin: 14px 0 0;
}

.switch-line {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--text-strong);
  font-weight: 700;
}

.form-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.form-grid-bottom {
  margin-top: 12px;
}

.rules-grid {
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
}

.form-grid label,
.rules-grid label {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.form-grid label span,
.rules-grid label span {
  color: var(--text-soft);
  font-size: 13px;
  font-weight: 700;
}

.span-2 {
  grid-column: span 2;
}

.input,
.select,
.textarea {
  width: 100%;
  border: 1px solid var(--hairline);
  border-radius: 12px;
  background: var(--surface);
  color: var(--text-strong);
  font: inherit;
  outline: none;
  padding: 10px 12px;
}

.input:focus,
.select:focus,
.textarea:focus {
  border-color: color-mix(in srgb, var(--accent) 45%, var(--hairline));
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 12%, transparent);
}

.input:disabled,
.select:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.textarea {
  min-height: 120px;
  resize: vertical;
}

.textarea-tall {
  min-height: 160px;
}

@media (max-width: 980px) {
  .config-grid, .rules-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 580px) {
  .ai-moderation { gap: 10px; }
  .form-grid { grid-template-columns: minmax(0, 1fr); }
  .span-2 { grid-column: auto; }
  .panel { padding: 12px; }
  .manager-head, .head-actions { gap: 6px; }
}
</style>
