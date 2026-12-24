<template>
  <section class="home-redesign">
    <div class="home-inner">
      <a class="replay-banner" href="/replay/" target="_blank" rel="noopener noreferrer">
        <img src="/replay/trophy.svg" alt="" width="38" height="38" />
        <span class="replay-label">
          <strong>2026 年度刷题回顾</strong>
          <span>Codeforces · AtCoder</span>
        </span>
        <span class="replay-cta">查看我的回顾 <span aria-hidden="true">↗</span></span>
      </a>
      <Transition name="aw-collapse">
        <PulseFirstVisitSheet
          v-if="showPulseFirstVisit"
          :progress="pulse.progressCount"
          :question-complete="pulse.state.communityCompleted"
          :challenge-complete="pulse.state.challengeCompleted"
          :poll-complete="pulse.state.pollCompleted"
          @close="showPulseFirstVisit = false"
        />
      </Transition>
      <section class="home-above-fold">
        <section class="hero-block">
          <div class="hero-kicker">ALGO WIKI</div>
          <h1 class="hero-title">
            欢迎来到
            <br />
            AlgoWiki!
          </h1>
          <p class="hero-subtitle">竞赛信息，一站就够</p>
        </section>

        <section class="feature-grid">
          <article class="feature-card feature-card--main">
            <div class="team-head">
              <div>
                <h2>Team</h2>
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
                  <img class="team-avatar" :src="resolveAvatar(member.avatar_url)" :alt="member.display_id" />
                  <span class="team-id">{{ member.display_id }}</span>
                </a>
                <div v-else class="team-member-card">
                  <img class="team-avatar" :src="resolveAvatar(member.avatar_url)" :alt="member.display_id" />
                  <span class="team-id">{{ member.display_id }}</span>
                </div>
              </template>
            </div>
          </article>

          <article class="feature-card feature-card--side feature-card--support">
            <span class="support-chip">
              <span class="support-chip-icon" aria-hidden="true">★</span>
              支持开源
            </span>
            <h3>喜欢这个项目?</h3>
            <p>如果它帮到了你，欢迎到 GitHub 给项目点一个 Star，支持持续更新与维护。</p>
            <a
              class="support-btn"
              :href="safeExternalHref(starRepoUrl) || undefined"
              target="_blank"
              rel="noopener noreferrer"
            >
              <span class="support-btn-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" focusable="false" aria-hidden="true">
                  <path
                    d="M12 .5a12 12 0 0 0-3.79 23.39c.6.11.82-.26.82-.58v-2.22c-3.34.73-4.04-1.42-4.04-1.42-.54-1.39-1.33-1.75-1.33-1.75-1.08-.75.08-.73.08-.73 1.2.08 1.83 1.24 1.83 1.24 1.06 1.84 2.79 1.31 3.47 1 .1-.79.42-1.31.76-1.61-2.66-.31-5.46-1.35-5.46-5.99 0-1.33.47-2.41 1.24-3.27-.13-.31-.54-1.56.12-3.26 0 0 1.01-.33 3.31 1.25a11.4 11.4 0 0 1 6.03 0c2.3-1.58 3.31-1.25 3.31-1.25.66 1.7.25 2.95.12 3.26.77.86 1.24 1.94 1.24 3.27 0 4.66-2.81 5.67-5.49 5.98.43.38.81 1.12.81 2.26v3.35c0 .32.22.7.83.58A12 12 0 0 0 12 .5z"
                  />
                </svg>
              </span>
              <span>前往 GitHub 点亮 Star</span>
            </a>
          </article>
        </section>
      </section>

      <section class="announcement-board" id="announcement-feed">
        <header class="announcement-head">
          <h2>最新公告</h2>
          <button type="button" class="view-all" @click="viewAllAnnouncements">
            查看全部 ›
          </button>
        </header>

        <div v-if="loadingAnnouncements" class="announcement-list">
          <div class="empty-state">
            <SkeletonBlock :lines="4" :line-height="20" label="正在加载最新公告" />
          </div>
        </div>
        <EmptyErrorState
          v-else-if="announcementsError"
          tone="error"
          title="公告暂时无法加载"
          :description="announcementsError"
          action-label="重新加载"
          @action="loadAnnouncementHistory"
        />
        <div v-else-if="announcementHistory.length > 0" class="announcement-list">
          <article
            v-for="(item, index) in announcementHistory"
            :key="item.id"
            class="announcement-item"
            role="button"
            tabindex="0"
            @click="openAnnouncement(item)"
            @keydown.enter.prevent="openAnnouncement(item)"
            @keydown.space.prevent="openAnnouncement(item)"
          >
            <div class="item-side">
              <span
                class="item-tag"
                :class="{
                  'item-tag--update': index > 0 && item.level !== 'emergency' && item.level !== 'important',
                  'item-tag--emergency': item.level === 'emergency',
                  'item-tag--important': item.level === 'important',
                }"
              >{{ announcementTagLabel(item, index) }}</span>
              <time class="item-date tabular-nums">{{ formatDateTime(item.created_at) }}</time>
            </div>

            <div class="item-main">
              <h3>{{ item.title }}</h3>
              <p>{{ item._excerpt }}</p>
              <div class="item-meta">
                <span class="item-meta-key">发布者</span>
                <span>{{ getAuthor(item) }}</span>
              </div>
            </div>

            <span class="item-arrow" aria-hidden="true">›</span>
          </article>
        </div>
        <EmptyErrorState v-else title="暂无已发布公告" description="站内发布的最新通知与更新记录将展示在这里。" />
      </section>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";

import api from "../services/api";
import EmptyErrorState from "../components/EmptyErrorState.vue";
import ImageUploadHelper from "../components/ImageUploadHelper.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import PulseFirstVisitSheet from "../components/pulse-demo/PulseFirstVisitSheet.vue";
import { renderMarkdown } from "../services/markdown";
import { useAuthStore } from "../stores/auth";
import { usePulseStore } from "../stores/pulse";
import { useUiStore } from "../stores/ui";
import { extractApiError, formatDateTime } from "../utils/format";
import { sanitizeHref } from "../utils/url";

const router = useRouter();
const auth = useAuthStore();
const pulse = usePulseStore();
const ui = useUiStore();
const showPulseFirstVisit = ref(false);
const announcementHistory = ref([]);
const loadingAnnouncements = ref(true);
const announcementsError = ref("");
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
const starRepoUrl = "https://github.com/NullResot/AlgoWiki";
const canEditTeam = computed(() => auth.isManager);
const displayTeamMembers = computed(() => {
  const list = Array.isArray(teamMembers.value) ? [...teamMembers.value] : [];
  const hasNullResot = list.some((item) => String(item?.display_id || "").toLowerCase() === "null_resot");
  if (!hasNullResot) {
    list.unshift(fallbackTeamMember);
  }
  return list;
});

async function loadAnnouncementHistory() {
  loadingAnnouncements.value = true;
  announcementsError.value = "";
  try {
    const { data } = await api.get("/announcements/published-history/", {
      params: { limit: 8 },
    });
    const rows = Array.isArray(data) ? data : [];
    announcementHistory.value = rows.map((item) => ({
      ...item,
      _excerpt: item?.summary
        ? String(item.summary).trim()
        : summarizeText(item?.content_md, 132),
    }));
  } catch (error) {
    announcementsError.value = extractApiError(error, "请检查网络连接后重试");
  } finally {
    loadingAnnouncements.value = false;
  }
}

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

async function viewAllAnnouncements() {
  await router.push({ name: "announcements" });
}

async function openAnnouncement(item) {
  if (!item?.id) {
    await viewAllAnnouncements();
    return;
  }
  await router.push({
    name: "announcements",
    query: { announcement: String(item.id) },
  });
}

function markdownToPlainText(value) {
  const html = renderMarkdown(value || "");
  if (typeof DOMParser !== "undefined") {
    const doc = new DOMParser().parseFromString(html, "text/html");
    return (doc.body.textContent || "").trim();
  }
  return html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
}

function summarizeText(value, limit = 96) {
  const text = markdownToPlainText(value).replace(/\n+/g, " ").replace(/\s+/g, " ").trim();
  if (text.length <= limit) {
    return text;
  }
  return `${text.slice(0, limit)}...`;
}

function announcementTagLabel(item, index) {
  if (item?.level === "emergency") return "紧急";
  if (item?.level === "important") return "重要";
  return index === 0 ? "最新" : "动态";
}

function getAuthor(item) {
  return item?.created_by?.username || "官方发布";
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
    ui.success(hasExisting ? "Team 信息已更新。" : "Team 信息已添加。");
  } catch (error) {
    ui.error(getErrorText(error, "Team 信息保存失败。"));
  } finally {
    savingTeamMember.value = false;
  }
}

async function deleteMyTeamMember() {
  if (!canEditTeam.value || !myTeamMember.value) return;
  const confirmed = await ui.confirm({
    title: "删除当前 Team 成员卡片？",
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
    ui.success("Team 成员已删除。");
  } catch (error) {
    ui.error(getErrorText(error, "删除 Team 成员失败。"));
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

watch(
  () => pulse.state.edition?.date,
  (dateKey, previousDateKey) => {
    if (previousDateKey && dateKey !== previousDateKey && pulse.showFirstVisit && !pulse.isComplete) {
      showPulseFirstVisit.value = true;
      pulse.dismissFirstVisit();
    }
  }
);

onMounted(async () => {
  await pulse.initialize().catch(() => {});
  if (pulse.showFirstVisit && !pulse.isComplete) {
    showPulseFirstVisit.value = true;
    pulse.dismissFirstVisit();
  }
  await Promise.allSettled([loadAnnouncementHistory(), loadTeamMembers(), loadMyTeamMember()]);
});
</script>

<style scoped>
.home-redesign {
  position: relative;
  isolation: isolate;
  width: 100%;
  overflow: hidden;
  overflow: clip;
  background: var(--surface-page);
}

.home-inner {
  position: relative;
  z-index: 2;
  width: 100%;
  max-width: 1420px;
  margin: 0 auto;
  padding: 10px clamp(14px, 2.4vw, 28px) 30px;
}

:global(html[data-theme="midnight"] .home-redesign) {
  background:
    radial-gradient(circle at 82% 16%, rgba(137, 102, 181, 0.1), transparent 31%),
    radial-gradient(circle at 24% 42%, rgba(92, 174, 156, 0.08), transparent 34%),
    linear-gradient(145deg, #03070b 0%, #071116 46%, #0b0c17 100%);
}

:global(html[data-theme="midnight"] .home-redesign::before) {
  content: "";
  position: absolute;
  z-index: 0;
  top: clamp(-250px, -13vw, -110px);
  left: clamp(-420px, -18vw, -170px);
  width: min(76vw, 1080px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: url("../assets/pulse/planet-obsidian.webp") center / 120% no-repeat;
  -webkit-mask-image: radial-gradient(
    circle at 50% 50%,
    black 0 58%,
    rgba(0, 0, 0, 0.78) 68%,
    transparent 82%
  );
  mask-image: radial-gradient(
    circle at 50% 50%,
    black 0 58%,
    rgba(0, 0, 0, 0.78) 68%,
    transparent 82%
  );
  opacity: 0.52;
  filter: saturate(0.78) contrast(1.08);
  pointer-events: none;
}

:global(html[data-theme="midnight"] .home-redesign::after) {
  content: "";
  position: absolute;
  z-index: 1;
  inset: 0;
  background:
    radial-gradient(circle at 8% 17%, rgba(238, 236, 229, 0.66) 0 1px, transparent 1.5px),
    radial-gradient(circle at 70% 12%, rgba(200, 167, 92, 0.55) 0 1px, transparent 1.6px),
    radial-gradient(circle at 89% 37%, rgba(126, 187, 188, 0.46) 0 1px, transparent 1.7px),
    radial-gradient(circle at 36% 68%, rgba(238, 236, 229, 0.42) 0 0.8px, transparent 1.4px),
    radial-gradient(circle at 58% 84%, rgba(90, 153, 184, 0.4) 0 0.8px, transparent 1.5px);
  background-size: 360px 320px, 520px 430px, 410px 370px, 620px 480px, 470px 390px;
  opacity: 0.62;
  pointer-events: none;
}

:global(html[data-theme="midnight"] .hero-block) {
  position: relative;
  z-index: 1;
  text-shadow: 0 18px 48px rgba(0, 0, 0, 0.46);
}

:global(html[data-theme="midnight"] .feature-card) {
  border-color: rgba(118, 162, 158, 0.16);
  background:
    radial-gradient(circle at 91% 8%, rgba(92, 174, 156, 0.08), transparent 29%),
    linear-gradient(135deg, rgba(7, 24, 26, 0.95), rgba(15, 21, 31, 0.94) 52%, rgba(25, 19, 35, 0.93));
  box-shadow:
    inset 0 1px 0 rgba(238, 236, 229, 0.035),
    0 22px 64px rgba(0, 0, 0, 0.2);
}

:global(html[data-theme="midnight"] .feature-card--support) {
  background:
    radial-gradient(circle at 8% 0%, rgba(200, 167, 92, 0.07), transparent 28%),
    linear-gradient(145deg, rgba(8, 25, 26, 0.96), rgba(12, 27, 31, 0.94) 58%, rgba(24, 20, 34, 0.94));
}

:global(html[data-theme="midnight"] .feature-card--support .support-chip) {
  background: rgba(200, 167, 92, 0.09);
  color: #d8c78f;
}

:global(html[data-theme="midnight"] .feature-card--support .support-btn) {
  color: #d8c78f;
  background: linear-gradient(135deg, rgba(10, 30, 31, 0.96), rgba(25, 20, 36, 0.94));
  box-shadow:
    inset 0 0 0 1px rgba(200, 167, 92, 0.28),
    inset 0 1px 0 rgba(238, 236, 229, 0.045);
}

:global(html[data-theme="midnight"] .feature-card--support:hover .support-btn) {
  box-shadow:
    inset 0 0 0 1px rgba(200, 167, 92, 0.42),
    inset 0 1px 0 rgba(238, 236, 229, 0.065),
    0 0 20px rgba(92, 174, 156, 0.07);
}

.home-above-fold {
  min-height: calc(100vh - 228px);
  min-height: max(640px, calc(100vh - 228px));
  min-height: max(640px, calc(100svh - 228px));
  display: grid;
  align-content: center;
  gap: clamp(18px, 2vw, 28px);
  padding: clamp(12px, 1.6vw, 20px) 0 clamp(14px, 2vw, 22px);
}

.hero-block {
  text-align: center;
  padding: clamp(10px, 2vw, 24px) 0 clamp(6px, 1.4vw, 14px);
  animation: fade-in-up 0.8s cubic-bezier(0.2, 0.8, 0.2, 1);
}

.hero-kicker {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
  color: var(--text-soft);
  background: var(--surface-chip);
  border: 1px solid var(--panel-border);
}

.hero-title {
  margin-top: 18px;
  font-family: var(--font-display);
  font-size: clamp(46px, 8.4vw, 124px);
  line-height: 0.96;
  letter-spacing: -0.03em;
  font-weight: 700;
  color: var(--text-strong);
}

.hero-subtitle {
  margin: 16px auto 0;
  max-width: 740px;
  font-size: clamp(16px, 1.8vw, 34px);
  font-weight: 500;
  line-height: 1.34;
  color: var(--text-quiet);
}

.replay-banner {
  margin: 6px auto 16px;
  display: flex;
  align-items: center;
  gap: 16px;
  width: 100%;
  min-height: 96px;
  padding: 18px clamp(20px, 3vw, 48px);
  text-align: left;
  color: white;
  border-radius: 16px;
  border: 1px solid #637dee;
  background: linear-gradient(90deg, #070e39 5%, #081846eb 22%, #0b195835 65%, #060c3499 100%),
    url("/replay/rooftop.webp") right 88% / cover no-repeat;
  box-shadow: 0 7px 18px #0a206823;
  text-decoration: none;
}
.replay-banner img { image-rendering: pixelated; }
.replay-label { display: grid; gap: 3px; color: #fff; line-height: 1.35; }
.replay-label strong { font-size: 21px; font-weight: 750; letter-spacing: .02em; }
.replay-label > span { font-size: 13px; color: #c8d9ff; }
.replay-cta {
  margin-left: auto;
  color: #211b36;
  background: #ffdc68;
  padding: 9px 14px;
  border-radius: 7px;
  box-shadow: 0 3px #d88b20;
  font-size: 14px;
  font-weight: 700;
  white-space: nowrap;
}
.replay-banner:hover .replay-cta { background: #fff1a8; }
.replay-banner:focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; }
@media (max-width: 540px) {
  .replay-banner { gap: 10px; padding: 12px; min-height: 84px; margin: 5px 0 11px; }
  .replay-banner img { width: 26px; height: 26px; }
  .replay-label strong { font-size: clamp(14px, 4.25vw, 19px); }
  .replay-label > span { font-size: 11px; }
  .replay-cta { padding: 8px; font-size: 12px; }
}
@media (max-width: 370px) {
  .replay-banner img { display: none; }
}

.feature-grid {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
  gap: clamp(14px, 1.7vw, 24px);
}

.feature-card {
  border-radius: var(--radius-lg);
  background: var(--surface);
  border: 1px solid var(--panel-border);
  box-shadow: var(--card-shadow);
  transition: transform 260ms ease, box-shadow 260ms ease;
}

.feature-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--card-shadow-hover);
}

.feature-card--main {
  position: relative;
  overflow: hidden;
  padding: clamp(20px, 2.2vw, 30px);
  min-height: 250px;
}

.feature-card--main::after {
  content: "";
  position: absolute;
  top: -120px;
  right: -120px;
  width: 300px;
  height: 300px;
  border-radius: 50%;
  background: var(--surface-highlight);
  filter: blur(24px);
  pointer-events: none;
}

.feature-card--main h2 {
  font-size: clamp(28px, 2.6vw, 44px);
  font-weight: 700;
  line-height: 1.1;
}

.feature-card--main p {
  margin: 10px 0 0;
  color: var(--text-quiet);
  font-size: clamp(16px, 1.25vw, 22px);
}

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

.team-grid {
  position: relative;
  z-index: 1;
  margin-top: 12px;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
}

.team-member-card {
  border-radius: var(--radius-md);
  border: 1px solid var(--panel-border-strong);
  background: var(--surface-strong);
  padding: 10px 8px 9px;
  display: grid;
  justify-items: center;
  gap: 8px;
  text-decoration: none;
  color: var(--text-strong);
  transition: transform 220ms ease, box-shadow 220ms ease, border-color 220ms ease;
}

.team-member-card:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--accent) 30%, transparent);
  box-shadow: var(--shadow-md);
}

.team-avatar {
  width: 46px;
  height: 46px;
  border-radius: 999px;
  object-fit: cover;
  border: 2px solid var(--panel-border);
  background: var(--surface-soft);
}

.team-id {
  font-size: 12px;
  font-weight: 600;
  line-height: 1.2;
  text-align: center;
  word-break: break-word;
}

.feature-card--side {
  padding: clamp(18px, 1.9vw, 26px);
  min-height: clamp(220px, 20vw, 250px);
  text-align: center;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  align-items: center;
  align-self: center;
}

.feature-card--support {
  text-align: left;
  align-items: flex-start;
  justify-content: flex-start;
  gap: 14px;
  padding: clamp(20px, 2vw, 28px);
  transition: transform 200ms ease, box-shadow 200ms ease, border-color 200ms ease;
}

.feature-card--support:hover {
  transform: translateY(-3px);
  box-shadow: var(--card-shadow-hover);
  border-color: color-mix(in srgb, var(--accent) 22%, transparent);
}

.support-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border-radius: 999px;
  padding: 6px 12px;
  background: var(--surface-warning);
  color: var(--surface-warning-text);
  font-size: 12px;
  font-weight: 600;
}

.support-chip-icon {
  font-size: 14px;
  line-height: 1;
}

.feature-card--support h3 {
  margin: 4px 0 0;
  font-size: clamp(24px, 1.6vw, 30px);
  line-height: 1.12;
}

.feature-card--support p {
  margin: 0;
  color: var(--text-soft);
  font-size: clamp(15px, 0.95vw, 17px);
  line-height: 1.5;
}

.support-btn {
  margin-top: 4px;
  width: 100%;
  border-radius: 999px;
  padding: 10px 16px;
  background: var(--accent-gradient);
  color: var(--accent-contrast);
  font-size: clamp(15px, 0.9vw, 17px);
  font-weight: 600;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  transition: filter 200ms ease, box-shadow 200ms ease, transform 200ms ease;
}

.feature-card--support:hover .support-btn {
  filter: brightness(1.04);
  box-shadow: var(--accent-shadow);
}

.support-btn:active {
  transform: translateY(1px);
}

.support-btn-icon {
  display: inline-flex;
  width: 18px;
  height: 18px;
}

.support-btn-icon svg {
  width: 100%;
  height: 100%;
  fill: currentColor;
}

.announcement-board {
  margin-top: clamp(18px, 2vw, 28px);
}

.announcement-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  margin-bottom: 16px;
  padding: 0 2px;
}

.announcement-head h2 {
  font-size: clamp(28px, 2.2vw, 42px);
  letter-spacing: -0.02em;
}

.view-all {
  border: 0;
  background: transparent;
  color: var(--accent);
  font-size: clamp(16px, 1vw, 18px);
  font-weight: 600;
  cursor: pointer;
}

.view-all:hover {
  text-decoration: underline;
}

.announcement-list {
  display: grid;
  gap: 14px;
}

.announcement-item {
  border-radius: var(--radius-lg);
  background: var(--surface-strong);
  border: 1px solid var(--panel-border);
  box-shadow: var(--shadow-sm);
  padding: 14px 16px;
  display: grid;
  grid-template-columns: 150px minmax(0, 1fr) 26px;
  gap: 16px;
  align-items: center;
  cursor: pointer;
  transition: transform 220ms ease, box-shadow 220ms ease, border-color 220ms ease;
}

.announcement-item:focus-visible {
  outline: 3px solid color-mix(in srgb, var(--accent) 26%, transparent);
  outline-offset: 2px;
}

.announcement-item:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
  border-color: color-mix(in srgb, var(--accent) 18%, transparent);
}

.item-side {
  display: grid;
  gap: 8px;
}

.item-tag {
  width: fit-content;
  border-radius: 999px;
  padding: 4px 12px;
  font-size: 13px;
  line-height: 1;
  letter-spacing: 0.06em;
  font-weight: 700;
  color: var(--accent);
  background: var(--accent-soft);
}

.item-tag--update {
  color: var(--text-soft);
  background: var(--label-bg);
}

.item-tag--emergency {
  color: var(--danger);
  background: color-mix(in srgb, var(--danger) 14%, var(--surface-strong));
}

.item-tag--important {
  color: var(--surface-warning-text);
  background: var(--surface-warning);
}

.item-date {
  color: var(--label-text);
  font-size: 14px;
  line-height: 1.35;
}

.item-main h3 {
  margin: 0;
  color: var(--text-strong);
  font-size: clamp(20px, 1.45vw, 28px);
  line-height: 1.2;
  transition: color 220ms ease;
}

.announcement-item:hover .item-main h3 {
  color: var(--accent);
}

.item-main p {
  margin: 6px 0 10px;
  color: var(--text-soft);
  font-size: clamp(15px, 1vw, 18px);
  line-height: 1.5;
}

.item-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--label-text);
  font-size: 14px;
}

.item-meta-key {
  border-radius: 8px;
  padding: 1px 8px;
  background: var(--label-bg);
}

.item-arrow {
  justify-self: end;
  color: var(--accent);
  font-size: 34px;
  line-height: 1;
  opacity: 0;
  transform: translateX(-10px);
  transition: opacity 220ms ease, transform 220ms ease;
}

.announcement-item:hover .item-arrow,
.announcement-item:focus-visible .item-arrow {
  opacity: 1;
  transform: translate3d(0, 0, 0);
}

.empty-state {
  margin: 0;
  border-radius: var(--radius-lg);
  background: var(--surface);
  border: 1px solid var(--panel-border);
  padding: 18px;
  color: var(--text-quiet);
}

@keyframes fade-in-up {
  from {
    opacity: 0;
    transform: translateY(20px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (max-width: 1200px) {
  .home-inner {
    max-width: 1100px;
  }

  .home-above-fold {
    min-height: calc(100vh - 112px);
    min-height: max(700px, calc(100vh - 112px));
    min-height: max(700px, calc(100svh - 112px));
  }

  .hero-title {
    font-size: clamp(42px, 8vw, 98px);
  }

  .feature-card--main {
    min-height: 220px;
  }

  .feature-card--side h3 {
    font-size: clamp(24px, 2vw, 34px);
  }

  .announcement-item {
    grid-template-columns: 118px minmax(0, 1fr) 24px;
  }

  .item-main h3 {
    font-size: clamp(22px, 1.7vw, 30px);
  }

  .item-main p {
    font-size: clamp(16px, 1.1vw, 20px);
  }
}

@media (max-width: 900px) {
  :global(html[data-theme="midnight"] .home-redesign::before) {
    top: -180px;
    left: 50%;
    width: min(142vw, 820px);
    opacity: 0.34;
    transform: translateX(-66%);
  }

  :global(html[data-theme="midnight"] .home-redesign::after) {
    opacity: 0.5;
  }

  .home-inner {
    padding: 10px 10px 24px;
  }

  .home-above-fold {
    min-height: auto;
    padding: 6px 0 0;
    gap: 22px;
  }

  .hero-title {
    font-size: clamp(36px, 12vw, 72px);
  }

  .hero-subtitle {
    font-size: clamp(15px, 4.9vw, 24px);
  }

  .feature-grid {
    margin-top: 22px;
    grid-template-columns: 1fr;
  }

  .feature-card {
    border-radius: var(--radius-lg);
  }

  .feature-card--main {
    min-height: auto;
    padding: 16px;
  }

  .feature-card--main h2 {
    font-size: clamp(28px, 7vw, 42px);
  }

  .feature-card--main p {
    font-size: clamp(16px, 4.5vw, 22px);
  }

  .team-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .team-manage-btn {
    width: 100%;
  }

  .team-editor {
    grid-template-columns: 1fr;
  }

  .team-editor-actions {
    justify-content: stretch;
  }

  .team-submit-btn,
  .team-delete-btn {
    flex: 1 1 0;
  }

  .team-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }

  .feature-card--side {
    padding: 20px;
    min-height: auto;
    align-self: stretch;
  }

  .feature-card--support {
    gap: 12px;
    padding: 18px;
  }

  .support-chip {
    font-size: 15px;
    padding: 6px 12px;
  }

  .support-chip-icon {
    font-size: 13px;
  }

  .feature-card--support h3 {
    margin-top: 4px;
    font-size: clamp(24px, 6.2vw, 30px);
  }

  .feature-card--support p {
    font-size: clamp(14px, 3.8vw, 17px);
  }

  .support-btn {
    width: 100%;
    font-size: 15px;
    padding: 10px 12px;
  }

  .support-btn-icon {
    width: 16px;
    height: 16px;
  }

  .announcement-board {
    margin-top: 24px;
  }

  .announcement-head h2 {
    font-size: clamp(28px, 8vw, 38px);
  }

  .view-all {
    font-size: 14px;
  }

  .announcement-item {
    grid-template-columns: 1fr;
    border-radius: 22px;
    padding: 14px;
    gap: 10px;
  }

  .item-side {
    grid-template-columns: auto 1fr;
    align-items: center;
    gap: 8px;
  }

  .item-date {
    font-size: 13px;
  }

  .item-main h3 {
    font-size: clamp(22px, 6vw, 30px);
  }

  .item-main p {
    font-size: clamp(15px, 4.2vw, 20px);
  }

  .item-arrow {
    display: none;
  }
}

@media (max-width: 600px) {
  :global(html[data-theme="midnight"] .home-redesign::before) {
    top: -80px;
    width: min(168vw, 690px);
    opacity: 0.25;
    transform: translateX(-72%);
  }

  .home-inner {
    padding: 6px 10px 20px;
  }

  .home-above-fold {
    padding-top: 4px;
    gap: 18px;
  }

  .hero-block {
    padding-top: 18px;
  }

  .hero-kicker {
    font-size: 11px;
  }

  .team-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 10px;
  }

  .team-member-card {
    padding: 10px 8px 9px;
    border-radius: var(--radius-md);
  }

  .team-avatar {
    width: 42px;
    height: 42px;
  }

  .team-id {
    font-size: 12px;
  }

  .announcement-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }

  .announcement-item {
    border-radius: var(--radius-lg);
    padding: 12px;
  }

  .item-side {
    grid-template-columns: 1fr;
    gap: 6px;
  }

  .item-meta {
    font-size: 13px;
    flex-wrap: wrap;
  }
}

@media (prefers-reduced-motion: reduce) {
  .hero-block,
  .feature-card,
  .announcement-item,
  .team-manage-btn,
  .team-delete-btn,
  .team-member-card,
  .feature-card--support,
  .support-btn,
  .item-main h3,
  .item-arrow {
    animation: none;
    transition: color var(--dur-fast, 80ms) ease, background-color var(--dur-fast, 80ms) ease;
    transform: none !important;
  }
}
</style>
