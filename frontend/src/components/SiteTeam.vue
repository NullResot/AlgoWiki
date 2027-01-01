<template>
  <section class="team">
    <div class="team-head">
      <div>
        <h2>项目维护者</h2>
      </div>
      <button
        v-if="canEditTeam"
        type="button"
        class="team-manage-btn"
        :aria-expanded="showTeamEditor"
        @click="toggleTeamEditor"
      >
        {{ showTeamEditor ? "收起" : myTeamMember ? "修改" : "添加" }}
      </button>
    </div>

    <Transition name="aw-collapse">
      <form v-if="canEditTeam && showTeamEditor" class="team-editor" @submit.prevent="submitMyTeamMember">
        <ImageUploadHelper label="上传头像" @uploaded="onTeamAvatarUploaded" />
        <input
          v-model.trim="teamForm.avatar_url"
          class="team-input"
          placeholder="头像链接（例如 https://...）"
          aria-label="头像链接"
        />
        <input
          v-model.trim="teamForm.display_id"
          class="team-input"
          placeholder="ID（例如 Null_Resot）"
          aria-label="展示 ID"
        />
        <input
          v-model.trim="teamForm.profile_url"
          class="team-input"
          placeholder="主页链接（例如 https://github.com/xxx）"
          aria-label="主页链接"
        />
        <div class="team-editor-actions">
          <button type="submit" class="team-submit-btn" :disabled="savingTeamMember || deletingTeamMember">
            {{ savingTeamMember ? "提交中..." : myTeamMember ? "保存修改" : "确认添加" }}
          </button>
          <button
            type="button"
            class="btn btn-mini"
            :disabled="savingTeamMember || deletingTeamMember"
            @click="toggleTeamEditor"
          >
            取消
          </button>
          <button
            v-if="myTeamMember"
            type="button"
            class="team-delete-btn"
            :disabled="savingTeamMember || deletingTeamMember"
            @click="deleteMyTeamMember"
          >
            {{ deletingTeamMember ? "删除中..." : "删除" }}
          </button>
        </div>
      </form>
    </Transition>

    <SkeletonBlock v-if="loadingTeam && !teamMembers.length" :lines="2" :line-height="44" label="团队成员加载中" />
    <div v-else class="team-grid">
      <template v-for="member in displayTeamMembers" :key="member.id">
        <a
          v-if="safeExternalHref(member.profile_url)"
          :href="safeExternalHref(member.profile_url)"
          target="_blank"
          rel="noopener noreferrer"
          class="team-member-card"
        >
          <img class="team-avatar" loading="lazy" @error="fallbackAvatar" :src="resolveAvatar(member.avatar_url)" :alt="member.display_id" />
          <span class="team-id">{{ member.display_id }}</span>
        </a>
        <div v-else class="team-member-card">
          <img class="team-avatar" loading="lazy" @error="fallbackAvatar" :src="resolveAvatar(member.avatar_url)" :alt="member.display_id" />
          <span class="team-id">{{ member.display_id }}</span>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import ImageUploadHelper from "./ImageUploadHelper.vue";
import SkeletonBlock from "./SkeletonBlock.vue";
import api from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { sanitizeHref } from "../utils/url";

const auth = useAuthStore();
const ui = useUiStore();
function fallbackAvatar(event) {
  const avatar = event.currentTarget;
  if (avatar.getAttribute("src") !== "/wiki-assets/default-avatar.svg") {
    avatar.src = "/wiki-assets/default-avatar.svg";
  }
}

const teamMembers = ref([]);
const loadingTeam = ref(true);
const myTeamMember = ref(null);
const savingTeamMember = ref(false);
const deletingTeamMember = ref(false);
const showTeamEditor = ref(false);
const teamForm = reactive({
  avatar_url: "",
  display_id: "",
  profile_url: "",
});

function onTeamAvatarUploaded(payload) {
  if (payload?.url) {
    teamForm.avatar_url = payload.url;
  }
}
const fallbackTeamMember = {
  id: "fallback-null-resot",
  display_id: "Null_Resot",
  avatar_url: "/wiki-assets/resot.png",
  profile_url: "https://github.com/NullResot",
};
const canEditTeam = computed(() => auth.isManager);
const displayTeamMembers = computed(() => {
  const list = Array.isArray(teamMembers.value) ? [...teamMembers.value] : [];
  const hasNullResot = list.some((item) => String(item?.display_id || "").toLowerCase() === "null_resot");
  if (!hasNullResot) {
    list.unshift(fallbackTeamMember);
  }
  return list;
});

async function loadTeamMembers() {
  loadingTeam.value = true;
  try {
    const { data } = await api.get("/team-members/");
    teamMembers.value = Array.isArray(data?.results) ? data.results : Array.isArray(data) ? data : [];
  } catch {
    teamMembers.value = [];
  } finally {
    loadingTeam.value = false;
  }
}

function applyMyTeamMemberToForm(item) {
  teamForm.avatar_url = item?.avatar_url || "";
  teamForm.display_id = item?.display_id || (!item ? auth.user?.username || "" : "");
  teamForm.profile_url = item?.profile_url || "";
}

async function loadMyTeamMember() {
  if (!auth.isAuthenticated || !canEditTeam.value) {
    myTeamMember.value = null;
    showTeamEditor.value = false;
    applyMyTeamMemberToForm(null);
    return;
  }
  try {
    const { data } = await api.get("/team-members/mine/");
    myTeamMember.value = data?.member || null;
    applyMyTeamMemberToForm(myTeamMember.value);
  } catch {
    myTeamMember.value = null;
  }
}

function safeExternalHref(value) {
  return sanitizeHref(value, { allowRelative: false });
}

function resolveAvatar(value) {
  const source = sanitizeHref(value, { allowRelative: true });
  if (!source) return "/wiki-assets/resot.png";
  return source;
}

function isHttpUrl(value) {
  return Boolean(sanitizeHref(value, { allowRelative: false }));
}

function getErrorText(error, fallback = "操作失败") {
  const payload = error?.response?.data;
  if (!payload) return fallback;
  if (typeof payload === "string") return payload;
  if (typeof payload.detail === "string") return payload.detail;
  if (Array.isArray(payload)) return payload.join("；");
  if (typeof payload === "object") {
    const parts = [];
    for (const [key, value] of Object.entries(payload)) {
      if (Array.isArray(value)) {
        parts.push(`${key}: ${value.join("；")}`);
      } else if (typeof value === "string") {
        parts.push(`${key}: ${value}`);
      }
    }
    if (parts.length) return parts.join("；");
  }
  return fallback;
}

function toggleTeamEditor() {
  showTeamEditor.value = !showTeamEditor.value;
  if (showTeamEditor.value && !myTeamMember.value && !teamForm.display_id) {
    teamForm.display_id = auth.user?.username || "";
  }
}

async function submitMyTeamMember() {
  if (!canEditTeam.value) return;
  const hasExisting = Boolean(myTeamMember.value);
  const payload = {
    avatar_url: String(teamForm.avatar_url || "").trim(),
    display_id: String(teamForm.display_id || "").trim(),
    profile_url: String(teamForm.profile_url || "").trim(),
  };
  if (!payload.display_id || !payload.profile_url) {
    ui.error("请填写 ID 和主页链接。");
    return;
  }
  if (!isHttpUrl(payload.profile_url)) {
    ui.error("主页链接格式不正确，请使用 http:// 或 https:// 开头的完整链接。");
    return;
  }
  if (payload.avatar_url && !sanitizeHref(payload.avatar_url, { allowRelative: true })) {
    ui.error("头像链接格式不正确，请使用完整链接，或通过上传头像按钮获取地址。");
    return;
  }

  savingTeamMember.value = true;
  try {
    await api.post("/team-members/mine/", payload);
    await Promise.all([loadTeamMembers(), loadMyTeamMember()]);
    showTeamEditor.value = false;
    ui.success(hasExisting ? "维护者信息已更新。" : "维护者信息已添加。");
  } catch (error) {
    ui.error(getErrorText(error, "维护者信息保存失败。"));
  } finally {
    savingTeamMember.value = false;
  }
}

async function deleteMyTeamMember() {
  if (!canEditTeam.value || !myTeamMember.value) return;
  const confirmed = await ui.confirm({
    title: "删除当前 维护者卡片？",
    message: "删除后前台首页将不再展示这张成员卡片，可随时重新添加。",
    confirmText: "确认删除",
    cancelText: "取消",
    tone: "danger",
  });
  if (!confirmed) return;

  deletingTeamMember.value = true;
  try {
    await api.delete("/team-members/mine/");
    await Promise.all([loadTeamMembers(), loadMyTeamMember()]);
    showTeamEditor.value = false;
    ui.success("维护者已删除。");
  } catch (error) {
    ui.error(getErrorText(error, "删除 维护者失败。"));
  } finally {
    deletingTeamMember.value = false;
  }
}

watch(
  () => [auth.isAuthenticated, auth.user?.role],
  async () => {
    await loadMyTeamMember();
  },
  { deep: false }
);

onMounted(() => Promise.allSettled([loadTeamMembers(), loadMyTeamMember()]));
</script>

<style scoped>
.team-head {
  position: relative;
  z-index: 1;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
}

.team-manage-btn {
  border: 0;
  border-radius: 999px;
  padding: 10px 20px;
  background: var(--accent-gradient);
  color: var(--accent-contrast);
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: transform 200ms ease, box-shadow 200ms ease, background-color 200ms ease;
  box-shadow: var(--accent-shadow);
}

.team-manage-btn:hover {
  transform: translateY(-1px);
}

.team-editor {
  position: relative;
  z-index: 1;
  margin-top: 16px;
  display: grid;
  grid-template-columns: minmax(140px, 0.9fr) repeat(3, minmax(0, 1fr)) auto;
  gap: 10px;
}

.team-editor-actions {
  display: inline-flex;
  align-items: stretch;
  gap: 8px;
}

.team-input {
  border: 1px solid var(--input-border);
  border-radius: 12px;
  padding: 10px 12px;
  font-size: 14px;
  background: var(--input-bg);
  color: var(--text);
}

.team-input:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--input-focus);
}

.team-submit-btn {
  border: 0;
  border-radius: 12px;
  background: var(--accent-gradient);
  color: var(--accent-contrast);
  padding: 10px 16px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  box-shadow: var(--accent-shadow);
}

.team-delete-btn {
  border: 1px solid color-mix(in srgb, var(--danger, #cf3f53) 45%, transparent);
  border-radius: 12px;
  background: color-mix(in srgb, var(--danger, #cf3f53) 14%, var(--surface-strong));
  color: var(--danger, #b42318);
  padding: 10px 16px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 180ms ease, border-color 180ms ease, transform 180ms ease;
}

.team-delete-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  background: color-mix(in srgb, var(--danger, #cf3f53) 18%, var(--surface-strong));
}

.team-submit-btn:disabled,
.team-delete-btn:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}


.team { margin-top: 16px; }
.team h2 { font-size: 17px; }
.team-grid { display: flex; gap: 14px 22px; flex-wrap: wrap; margin-top: 14px; }
.team-member-card { display: flex; gap: 8px; align-items: center; font-size: 14px; color: var(--text-soft); }
.team-member-card:hover { color: var(--accent); }
.team-avatar { width: 32px; height: 32px; border-radius: 50%; object-fit: cover; }
.team-id { overflow-wrap: anywhere; }
@media (max-width: 960px) {
  .team-editor { grid-template-columns: 1fr; }
  .team-editor-actions { flex-wrap: wrap; }
}
</style>
