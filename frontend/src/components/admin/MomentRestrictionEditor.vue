<template>
  <section class="restriction" aria-labelledby="restriction-title">
    <h3 id="restriction-title">账号权限</h3>
    <form v-if="!account" class="lookup" @submit.prevent="load">
      <label>
        <span>查找方式</span>
        <select class="select" v-model="mode" :disabled="loading" @change="query = ''; error = ''">
          <option value="username">完整用户名</option>
          <option value="user">用户编号</option>
        </select>
      </label>
      <label>
        <span>{{ mode === "username" ? "用户名" : "用户编号" }}</span>
        <input ref="searchInput" v-model.trim="query" class="input" :disabled="loading" maxlength="150"
          :inputmode="mode === 'user' ? 'numeric' : 'text'" required autocomplete="off" />
      </label>
      <button type="submit" class="btn btn-accent" :disabled="loading || !query">{{ loading ? "查找中…" : "载入权限" }}</button>
    </form>
    <p v-if="!account" class="meta">请精确查找，再核对用户名和编号。查找不会更改权限。</p>
    <template v-else>
      <header>
        <div>
          <h4 ref="accountTitle" tabindex="-1">{{ account.username }} · 编号 {{ account.id }}</h4>
          <p class="meta">{{ version ? "最近修改 " + formatDateTime(version) : "尚未设置限制，当前使用默认权限。" }}</p>
        </div>
        <button type="button" class="btn btn-mini" @click="changeAccount" :disabled="busy">更换账号</button>
      </header>
      <fieldset :disabled="busy || conflict">
        <legend>动态社区权限</legend>
        <div class="switches">
          <label v-for="option in options" :key="option.key">
            <input type="checkbox" v-model="form[option.key]" />
            {{ option.label }}
          </label>
        </div>
        <label>
          <span>临时禁言至（设备本地时间，留空取消）</span>
          <input v-model="form.muted_until" class="input" type="datetime-local" />
        </label>
        <label>
          <span>调整原因</span>
          <textarea v-model.trim="form.reason" class="textarea" maxlength="300" rows="3"></textarea>
        </label>
      </fieldset>
      <div class="buttons">
        <button type="button" class="btn" :disabled="busy" @click="refresh">重新载入</button>
        <button type="button" class="btn btn-accent" :disabled="busy || !dirty || conflict" @click="save">
          {{ saving ? "保存中…" : "保存权限" }}
        </button>
      </div>
    </template>
    <p v-if="error" class="warning" role="alert">{{ error }}</p>
  </section>
</template>

<script setup>
import { computed, nextTick, reactive, ref } from "vue";
import api from "../../services/api";
import { useUiStore } from "../../stores/ui";
import { useUnsavedGuard } from "../../composables/useUnsavedGuard";
import { extractApiError, formatDateTime } from "../../utils/format";
import { changedSettings } from "../../utils/moderationActivity";
import { goToReadingTarget } from "../../utils/motion";

const ui = useUiStore();
const mode = ref("username");
const query = ref("");
const loading = ref(false);
const saving = ref(false);
const conflict = ref(false);
const error = ref("");
const account = ref(null);
const version = ref(null);
const accountTitle = ref(null);
const searchInput = ref(null);
const options = [
  { key: "can_post", label: "允许发帖" },
  { key: "can_comment", label: "允许评论" },
  { key: "can_react", label: "允许点赞和收藏" },
  { key: "can_upload_images", label: "允许发图" },
  { key: "can_enter_hot", label: "允许进入热门榜" },
];
const form = reactive({});
const initial = ref({});
const busy = computed(() => loading.value || saving.value);
const changes = computed(() => changedSettings(initial.value, form));
const dirty = computed(() => Boolean(account.value && Object.keys(changes.value).length));
const { confirmDiscard } = useUnsavedGuard(dirty, {
  title: "放弃权限修改？", message: "尚未保存的权限调整会丢失，账号原有权限保持不变。",
});

async function mayLeave() {
  return !busy.value && await confirmDiscard({ confirmText: "放弃修改" });
}
defineExpose({ mayLeave });

function populate(user, record) {
  account.value = { id: user.id, username: user.username };
  version.value = record?.updated_at ?? null;
  for (const option of options) form[option.key] = record?.[option.key] ?? true;
  form.reason = record?.reason || "";
  form.muted_until = record?.muted_until ? formatDateTime(record.muted_until).replace(" ", "T") : "";
  initial.value = { ...form };
  conflict.value = false;
}

async function load() {
  if (busy.value) return;
  if (mode.value === "user" && !/^[1-9]\d{0,18}$/.test(query.value)) {
    error.value = "请输入正整数编号。";
    return;
  }
  loading.value = true;
  error.value = "";
  try {
    const params = account.value ? { user: account.value.id } : { [mode.value]: query.value };
    const { data } = await api.get("/moment-restrictions/for-user/", { params });
    if (!data?.user?.id || !data.user.username || !("restriction" in data)) throw new Error("Invalid response");
    populate(data.user, data.restriction);
    await nextTick();
    goToReadingTarget(accountTitle.value);
  } catch (err) {
    error.value = extractApiError(err, "查找失败，请核对完整用户名或编号。");
  } finally {
    loading.value = false;
  }
}

async function refresh() {
  if (await mayLeave()) await load();
}

async function changeAccount() {
  if (!(await mayLeave())) return;
  account.value = null;
  query.value = "";
  error.value = "";
  await nextTick();
  searchInput.value?.focus();
}

async function save() {
  if (busy.value || conflict.value || !dirty.value) return;
  const target = account.value;
  const patch = { ...changes.value };
  const confirmed = await ui.confirm({
    title: "确认保存权限调整？",
    message: "将修改「" + target.username + "」（编号 " + target.id + "）的社区权限。",
    confirmText: "确认保存", cancelText: "返回核对",
  });
  if (!confirmed || account.value !== target || busy.value) return;
  saving.value = true;
  error.value = "";
  try {
    if ("muted_until" in patch) patch.muted_until = patch.muted_until ? new Date(patch.muted_until).toISOString() : null;
    const { data } = await api.post("/moment-restrictions/for-user/", {
      user: target.id, username: target.username, base_updated_at: version.value, ...patch,
    });
    if (data?.user?.id !== target.id || !data.updated_at) throw new Error("Incomplete save response");
    populate(target, data);
    ui.success("已更新「" + target.username + "」的社区权限");
  } catch (err) {
    conflict.value = err?.response?.status === 409;
    error.value = extractApiError(err, "未能确认保存结果，请重新载入后核对。");
  } finally {
    saving.value = false;
  }
}
</script>

<style scoped>
.restriction, fieldset, label { display: grid; gap: 10px; min-width: 0; }
.restriction { gap: 14px; }
h3,h4,p { margin: 0; }
h4 { scroll-margin-top: 90px; }
header,.buttons,.switches { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
header { justify-content: space-between; }
.buttons { justify-content: flex-end; }
.switches label { display: inline-flex; align-items: center; }
label { font-size: .875rem; gap: 5px; }
.lookup { display: grid; align-items: end; gap: 10px; grid-template-columns: 150px minmax(0,1fr) auto; }
fieldset { border: 1px solid var(--hairline-strong); border-radius: var(--radius-sm); padding: 16px; margin: 0; }
legend { font-weight: 700; font-size: 0.9rem; padding: 0 6px; }
.warning { border-left: 3px solid var(--danger); padding-left: 10px; }
input, textarea, select { max-width: 100%; min-width: 0; }
@media (max-width: 640px) {
  .lookup { grid-template-columns: minmax(0,1fr); }
  fieldset { padding: 12px; }
}
</style>
