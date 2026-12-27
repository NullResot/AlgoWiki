<template>
  <section class="home-redesign">
    <div class="home-inner">
      <section class="home-above-fold">
        <div class="intro">
          <div>
            <div class="latest-slot">
              <Transition name="latest-reveal">
                <button v-if="announcementHistory.length" type="button" class="latest"
                  aria-haspopup="dialog" @click="selectedNotice = announcementHistory[0]">
                  <Megaphone :size="14" />
                  <span>{{ announcementHistory[0].title }}</span>
                  <IconChevronRight :size="14" />
                </button>
                <span v-else-if="loadingAnnouncements" class="latest-placeholder" aria-hidden="true"></span>
              </Transition>
            </div>
            <h1>算法竞赛知识库</h1>
            <p>从入门指南到赛场技巧，查算法、练真题、看赛程。</p>
            <div class="shortcuts">
              <UButton to="/wiki" size="xl"><IconBookOpen :size="16" />阅读 Wiki</UButton>
              <UButton variant="outline" to="/competition-calendar" size="xl"><IconCalendarDays :size="16" />竞赛日历</UButton>
            </div>
          </div>
          <PathDemo />
        </div>
        <nav class="guide-links" aria-label="快速访问">
          <RouterLink v-for="item in destinations" :key="item.to" :to="item.to">
            <component :size="16" :is="item.icon" />
            <div><strong>{{ item.name }}</strong><span>{{ item.description }}</span></div>
            <IconArrowUpRight :size="16" />
          </RouterLink>
        </nav>
      </section>
      <div class="community">
      <section class="announcement-board" id="announcement-feed">
        <header class="announcement-head">
          <h2><Megaphone :size="18" />站内公告</h2>
          <UButton variant="ghost" color="neutral" class="view-all" to="/announcements">查看全部<IconChevronRight />
          </UButton>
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
          <button type="button" aria-haspopup="dialog"
            v-for="(item, index) in announcementHistory"
            :key="item.id"
            class="announcement-item"
            @click="selectedNotice = item"
          >
            <span class="announcement-line">
              <UBadge v-if="item.level === 'emergency' || item.level === 'important'" variant="soft"
                :color="item.level === 'emergency' ? 'error' : 'warning'">{{ item.level === "emergency" ? "紧急" : "重要" }}</UBadge>
              <strong>{{ item.title }}</strong>
              <time :datetime="item.created_at" class="item-date tabular-nums">{{ formatDate(item.created_at) }}</time>
              <IconChevronRight :size="15" />
            </span>
            <span v-if="index === 0 && item._excerpt" class="excerpt">{{ item._excerpt }}</span>
          </button>
        </div>
        <EmptyErrorState v-else title="暂无已发布公告" description="站内发布的最新通知与更新记录将展示在这里。" />
      </section>
      <AnnouncementModal preview :visible="!!selectedNotice" :announcement="selectedNotice" @close="selectedNotice = null" />
      <a class="replay-banner" href="/replay/" target="_blank" rel="noopener noreferrer">
        <img src="/replay/trophy.svg" alt="" width="38" height="38" />
        <span class="replay-label">
          <strong>2026 年度刷题回顾</strong>
          <span>Codeforces · AtCoder</span>
        </span>
        <span class="replay-cta">查看我的回顾 <span aria-hidden="true">↗</span></span>
      </a>
      </div>
        <section class="feature-grid">
          <article class="feature-card feature-card--main">
            <div class="team-head">
              <div>
                <h2>维护团队</h2>
              </div>
              <UButton variant="ghost" color="neutral"
                v-if="canEditTeam"
                type="button"
                class="team-manage-btn"
                :aria-expanded="showTeamEditor"
                @click="toggleTeamEditor"
              >
                {{ showTeamEditor ? "收起" : myTeamMember ? "修改" : "添加" }}
              </UButton>
            </div>

            <Transition name="aw-collapse">
              <form v-if="canEditTeam && showTeamEditor" class="team-editor" @submit.prevent="submitMyTeamMember">
                <ImageUploadHelper label="上传头像" @uploaded="onTeamAvatarUploaded" />
                <UInput variant="none"
                  v-model.trim="teamForm.avatar_url"
                  class="field-shell" :ui="{ base: 'team-input' }"
                  placeholder="头像链接（例如 https://...）"
                  aria-label="头像链接" />
                <UInput variant="none"
                  v-model.trim="teamForm.display_id"
                  class="field-shell" :ui="{ base: 'team-input' }"
                  placeholder="ID（例如 Null_Resot）"
                  aria-label="展示 ID" />
                <UInput variant="none"
                  v-model.trim="teamForm.profile_url"
                  class="field-shell" :ui="{ base: 'team-input' }"
                  placeholder="主页链接（例如 https://github.com/xxx）"
                  aria-label="主页链接" />
                <div class="team-editor-actions">
                  <UButton variant="ghost" color="neutral" type="submit" class="team-submit-btn" :disabled="savingTeamMember || deletingTeamMember">
                    {{ savingTeamMember ? "提交中..." : myTeamMember ? "保存修改" : "确认添加" }}
                  </UButton>
                  <UButton variant="outline" color="neutral" size="sm"
                    type="button"
                    class="btn btn-mini"
                    :disabled="savingTeamMember || deletingTeamMember"
                    @click="toggleTeamEditor"
                  >
                    取消
                  </UButton>
                  <UButton variant="ghost" color="neutral"
                    v-if="myTeamMember"
                    type="button"
                    class="team-delete-btn"
                    :disabled="savingTeamMember || deletingTeamMember"
                    @click="deleteMyTeamMember"
                  >
                    {{ deletingTeamMember ? "删除中..." : "删除" }}
                  </UButton>
                </div>
              </form>
            </Transition>

            <SkeletonBlock v-if="loadingTeam && !teamMembers.length" :lines="2" :line-height="44" label="团队成员加载中" />
            <div v-else class="team-grid">
              <p v-if="!displayTeamMembers.length" class="meta">暂无成员信息</p>
              <template v-for="member in displayTeamMembers" :key="member.id">
                <a
                  v-if="safeExternalHref(member.profile_url)"
                  :href="safeExternalHref(member.profile_url)"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="team-member-card"
                >
                  <img class="team-avatar" :src="resolveAvatar(member.avatar_url)" alt="" />
                  <span class="team-id">{{ member.display_id }}</span>
                  <IconArrowUpRight :size="15" />
                </a>
                <div v-else class="team-member-card">
                  <img class="team-avatar" :src="resolveAvatar(member.avatar_url)" alt="" />
                  <span class="team-id">{{ member.display_id }}</span>
                </div>
              </template>
            </div>
          </article>

          <article class="project-links">
            <div>
              <h2>参与 AlgoWiki</h2>
              <p>查看源码、反馈问题，或为项目点亮一颗星。</p>
            </div>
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
              <span>GitHub</span><IconArrowUpRight :size="15" />
            </a>
          </article>
        </section>
    </div>
  </section>
</template>

<script setup>
import { Megaphone, ArrowUpRight as IconArrowUpRight, BookOpen as IconBookOpen, Braces as IconBraces, CalendarDays as IconCalendarDays, ChevronRight as IconChevronRight, Compass as IconCompass, Trophy as IconTrophy, Users as IconUsers } from "@lucide/vue";
import AnnouncementModal from "../components/AnnouncementModal.vue";
import PathDemo from "../components/PathDemo.vue";
import { computed, onMounted, reactive, ref, watch } from "vue";

import api from "../services/api";
import EmptyErrorState from "../components/EmptyErrorState.vue";
import ImageUploadHelper from "../components/ImageUploadHelper.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { renderMarkdown } from "../services/markdown";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { extractApiError, formatDate } from "../utils/format";
import { sanitizeHref } from "../utils/url";

const destinations = [
  { name: "竞赛入门", description: "从第一场比赛开始", icon: IconCompass, to: "/wiki" },
  { name: "解题技巧", description: "复习常用 Trick", icon: IconBraces, to: "/extra/tricks" },
  { name: "锦标赛", description: "查阅赛程与历年题目", icon: IconTrophy, to: "/competitions?tab=schedule" },
  { name: "贡献榜", description: "认识社区贡献者", icon: IconUsers, to: "/contributions" },
];
const auth = useAuthStore();
const ui = useUiStore();
const selectedNotice = ref(null);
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
    ui.error(announcementsError.value);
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

onMounted(async () => {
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
  background: var(--ui-bg);
}

.home-inner {
  position: relative;
  z-index: 2;
  width: 100%;
  max-width: var(--site-width);
  margin: 0 auto;
  padding: 10px clamp(14px, 2.4vw, 28px) 30px;
}

.home-above-fold { display:grid; gap:36px; padding:24px 0 6px; }
.intro {
  position:relative;
  display:grid;
  grid-template-columns:minmax(0,1fr) minmax(0,1.04fr);
  align-items:center;
  gap:32px;
  padding:32px 0;
}
.intro::before {
  content:"";
  position:absolute;
  inset:-50px -25vw -80px;
  z-index:-1;
  background:
    linear-gradient(90deg, var(--ui-border) 1px, transparent 1px) center / 48px 48px,
    linear-gradient(var(--ui-border) 1px, transparent 1px) center / 48px 48px,
    var(--ui-color-primary-100);
  mask-image:radial-gradient(ellipse 42% 68% at 68% 44%, #0009, transparent);
}
.intro > div:first-child { min-width:0; }
.latest-slot {
  display:grid;
  grid-template-columns:minmax(0,1fr);
  height:32px;
  margin-bottom:20px;
}
.latest-slot > * { grid-area:1 / 1; justify-self:start; }
.latest-placeholder { width:min(168px,100%); border-radius:99px; background:var(--ui-color-primary-50); }
@media (max-width:820px) {
  .latest-slot > * { justify-self:center; }
}
@media (prefers-reduced-motion: no-preference) {
  .latest-placeholder { animation:latest-wait 160ms ease-out 180ms backwards; }
  @keyframes latest-wait { from { opacity:0; } }
  .latest-reveal-enter-active { transition:opacity 220ms ease-out; }
  .latest-reveal-enter-from { opacity:0; }
}
.latest {
  display:inline-flex;
  font-family:inherit;
  cursor:pointer;
  max-width:100%;
  align-items:center;
  gap:8px;
  padding:5px 10px;
  border-radius:99px;
  font-size:13px;
  color:var(--ui-primary-text);
  background:var(--ui-color-primary-50);
  border:1px solid var(--ui-color-primary-100);
  min-width:0;
}
.latest svg { flex:none; }
.latest span { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.latest:hover { border-color:var(--ui-color-primary-300); }
.intro h1 { margin:0; font-size:clamp(38px,4.35vw,62px); letter-spacing:-.035em; line-height:1.16; font-weight:700; }
.intro p { color:var(--ui-text-toned); margin:18px 0 30px; font-size:clamp(15px,1.3vw,18px); line-height:1.7; }
.shortcuts { display:flex; gap:12px; }
.shortcuts a { justify-content:center; padding:11px 18px; gap:9px; border-radius:var(--radius-lg); }
.shortcuts a:last-child { color:var(--ui-text-highlighted); background:var(--ui-bg); box-shadow:inset 0 0 0 1px var(--ui-border-accented); }
.shortcuts a:last-child:hover { background:var(--ui-bg-muted); }
@media(max-width:820px){
  .intro {grid-template-columns:minmax(0,1fr); padding:30px 0 0; gap:32px; text-align:center;}
  .intro::before {mask-image:radial-gradient(ellipse 55% 48% at 50% 58%,#0008,transparent);}
  .intro h1 {font-size:clamp(32px,9vw,48px);}
  .intro p {margin:12px 0 22px;font-size:clamp(13px,3.6vw,16px);}
  .shortcuts {justify-content:center;}
  .shortcuts a {padding:10px 14px;}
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
  border-radius: var(--radius-xl);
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
  border-radius: var(--radius-md);
  box-shadow: 0 3px #d88b20;
  font-size: 14px;
  font-weight: 700;
  white-space: nowrap;
}
.replay-banner:hover .replay-cta { background: #fff1a8; }
.replay-banner:focus-visible { outline: 3px solid var(--ui-primary); outline-offset: 3px; }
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
  display:grid;
  grid-template-columns:repeat(2,minmax(0,1fr));
  gap:32px;
  padding:26px 0 6px;
  border-top:1px solid var(--ui-border);
}
.feature-grid h2 {font-size:18px;line-height:1.4;letter-spacing:-.02em;}
.team-head,.project-links,.team-grid,.team-member-card,.support-btn {
  display:flex;
  align-items:center;
}
.team-head {gap:16px;}
.team-grid {gap:12px 24px;flex-wrap:wrap;margin-top:12px;}
.team-member-card {
  gap:10px;
  min-width:0;
  max-width:100%;
  color:var(--ui-text-toned);
  font-size:15px;
  font-weight:600;
}
.team-id {overflow-wrap:anywhere;}
.team-avatar {
  width:40px;
  height:40px;
  flex:none;
  border-radius:50%;
  object-fit:cover;
  box-shadow:0 0 0 2px var(--ui-bg),0 0 0 3px var(--ui-border);
}
.team-member-card svg {color:var(--ui-text-muted);flex:none;}
a.team-member-card:hover,a.team-member-card:hover svg {color:var(--ui-primary-text);}
a.team-member-card:hover img {box-shadow:0 0 0 2px var(--ui-bg),0 0 0 3px var(--ui-color-primary-300);}
.project-links {
  justify-content:space-between;
  gap:16px;
  padding-left:32px;
  border-left:1px solid var(--ui-border);
  align-self:start;
  min-height:77px;
}
.project-links p {margin:8px 0 0;color:var(--ui-text-muted);font-size:14px;}
.support-btn {
  flex:none;
  gap:8px;
  padding:8px 13px;
  color:var(--ui-text-highlighted);
  font-size:14px;
  font-weight:600;
  border:1px solid var(--ui-border);
  border-radius:var(--radius-lg);
  background:var(--ui-bg);
  box-shadow:var(--shadow-sm);
}
.support-btn:hover {background:var(--ui-bg-muted);border-color:var(--ui-border-accented);}
.support-btn-icon {display:flex;width:18px;height:18px;}
.support-btn-icon svg {width:100%;height:100%;fill:currentColor;}
.team-manage-btn {color:var(--ui-primary-text);}
.team-editor {display:grid;gap:12px;margin:16px 0;min-width:0;}
.team-editor-actions {display:flex;align-items:center;gap:8px;flex-wrap:wrap;}
.team-editor :deep(.team-input) {width:100%;padding:9px 12px;border:1px solid var(--ui-border);border-radius:var(--radius-md);}
.team-editor :deep(.team-input:focus) {border-color:var(--ui-primary);box-shadow:0 0 0 3px var(--focus-ring);}
.team-submit-btn {background:var(--ui-primary-text);color:var(--ui-bg);}
.team-submit-btn:hover {background:var(--ui-color-primary-800);}
.team-delete-btn {color:var(--ui-error);}
.announcement-head,.announcement-head h2,.announcement-line {display:flex;align-items:center;gap:10px;}
.announcement-head {justify-content:space-between;}
.announcement-head h2 svg,.view-all {color:var(--ui-primary-text);}
.announcement-list {max-height:280px;overflow:auto;scrollbar-width:thin;overscroll-behavior:contain;}
.announcement-item {
  display:block;
  padding:14px 8px;
  text-align:left;
  width:100%;
  border:0;
  background:transparent;
  font:inherit;
  color:inherit;
  cursor:pointer;
}
.announcement-item + .announcement-item {border-top:1px solid var(--ui-border);}
.announcement-item:focus-visible {outline-offset:-2px;}
.announcement-line strong {font-size:15px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;}
.announcement-line svg {flex:none;color:var(--ui-text-muted);}
.announcement-item:hover strong,.announcement-item:hover svg {color:var(--ui-primary-text);}
.item-date {font-size:12px;margin-left:auto;color:var(--ui-text-muted);white-space:nowrap;}
.excerpt {display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin-top:6px;font-size:14px;color:var(--ui-text-muted);line-height:1.65;overflow-wrap:anywhere;}
@media(max-width:520px) {
  .project-links {flex-direction:column;align-items:flex-start;gap:12px;}
}
@media(max-width:960px) {
  .feature-grid {grid-template-columns:1fr;gap:22px;}
  .project-links {padding:20px 0 0;border-left:0;border-top:1px solid var(--ui-border);}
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

}

@media (max-width: 600px) {

  .home-inner {
    padding: 6px 16px 20px;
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

  .announcement-line { flex-wrap: wrap; gap: 6px 8px; }
  .announcement-line strong {flex:1;}
  .item-date {width:100%;order:1;}
}

@media (prefers-reduced-motion: reduce) {
  .hero-block,
  .feature-card,
  .announcement-item,
  .team-manage-btn,
  .team-delete-btn,
  .team-member-card,
  .feature-card--support,
  .support-btn {
    animation: none;
    transition: color var(--dur-fast, 80ms) ease, background-color var(--dur-fast, 80ms) ease;
    transform: none !important;
  }
}

.home-inner .home-above-fold { min-height:0; }
.home-inner .replay-banner {margin:0; border-radius:var(--radius-xl); box-shadow:var(--card-shadow);}

.guide-links { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:14px; }
.guide-links a {
  display:flex; align-items:center; gap:14px; min-width:0;
  padding:20px 18px;
  background:var(--ui-bg);
  border:1px solid var(--ui-border);
  border-radius:var(--radius-lg);
  box-shadow:var(--card-shadow),var(--inner-highlight);
  transition:transform var(--dur-base,220ms) var(--ease-out,ease), box-shadow var(--dur-base,220ms) var(--ease-out,ease), border-color var(--dur-fast,150ms) ease;
}
.guide-links a:hover {
  transform:translateY(-2px);
  border-color:color-mix(in oklab, var(--ui-primary) 28%, var(--ui-border));
  box-shadow:var(--card-shadow-hover),var(--inner-highlight);
}
.guide-links a > :first-child {
  width:34px; height:34px; padding:7px; flex:none;
  color:var(--ui-primary-text);
  border-radius:var(--radius-md);
  background:color-mix(in oklab, var(--ui-primary) 10%, var(--ui-bg));
}
.guide-links a > :last-child { color:var(--ui-text-dimmed);margin-left:auto;transition:transform var(--dur-fast,150ms) var(--ease-out,ease); }
.guide-links a:hover > :last-child { transform:translate(2px,-2px); color:var(--ui-primary-text); }
.guide-links div { display:grid;gap:3px; }
.guide-links strong { color:var(--ui-text-highlighted);font-size:15px;font-weight:600;letter-spacing:-.01em; }
.guide-links div span { color:var(--ui-text-muted);font-size:13px; }

.community { display:grid;grid-template-columns:minmax(0,1.6fr) minmax(320px,1fr);gap:20px;align-items:stretch;margin:22px 0 32px; }
.announcement-board {
  background:var(--ui-bg);
  border:1px solid var(--ui-border);
  border-radius:var(--radius-xl);
  box-shadow:var(--card-shadow),var(--inner-highlight);
  padding:22px 24px;
  min-width:0;
}
.announcement-head { margin-bottom:6px; }
.announcement-head h2 { font-size:19px;letter-spacing:-.02em; }
.announcement-item {
  margin:0;
  border-radius:var(--radius-md);
  transition:background-color var(--dur-fast,150ms) ease;
}
.announcement-item:hover { background:var(--ui-bg-muted); }
.community .replay-banner { display:flex;align-items:flex-start;flex-direction:column;min-height:202px;justify-content:center;gap:12px;padding:24px;background-position:70% 80%;border:1px solid #637dee;box-shadow:var(--card-shadow); }
.community .replay-banner img {display:none;}
.community .replay-cta { margin:0; font-size:12px;padding:6px 10px; }

@media(max-width:960px){
 .guide-links {grid-template-columns:1fr 1fr;}
 .guide-links a {padding:16px;gap:12px;}
 .community {grid-template-columns:minmax(0,1fr);gap:20px;}
 .community .replay-banner {min-height:140px;}
}
@media(max-width:540px){
 .guide-links {gap:10px;}
 .guide-links a {padding:14px 10px;gap:8px;}
 .guide-links a > :first-child {width:28px;height:28px;padding:5px;}
 .guide-links a > :last-child {display:none;}
 .guide-links div span {font-size:11px;}
 .guide-links strong {font-size:14px;}
 .announcement-board {padding:18px;}
}
@media(max-width:375px){
  .guide-links a {flex-direction:column; text-align:center;}
}
</style>
