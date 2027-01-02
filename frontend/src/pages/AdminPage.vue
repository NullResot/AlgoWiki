<template>
  <section class="admin-shell">
    <header class="admin-shell-head">
      <div class="admin-shell-copy">
        <h1>{{ currentSectionConfig.label }}</h1>
        <p class="meta">{{ currentSectionConfig.description }}</p>
      </div>
      <div class="admin-shell-actions">
        <RouterLink class="btn" :to="{ name: 'review' }">内容审核</RouterLink>
        <a class="btn" href="/admin/" target="_blank" rel="noopener">Django 后台 ↗</a>
      </div>
    </header>

    <label class="admin-picker">
      <span>管理分区</span>
      <select class="select" :value="currentSection" @change="router.push(buildAdminSectionRoute($event.target.value))">
        <optgroup v-for="group in adminSectionGroups" :key="group.label" :label="group.label">
          <option v-for="item in group.items" :key="item.key" :value="item.key">{{ item.label }}</option>
        </optgroup>
      </select>
    </label>
    <details class="pending-overview">
      <summary>待处理事项 <strong>{{ overviewLoading ? "加载中…" : overview ? pendingSummary.total : "暂时无法获取" }}</strong></summary>
      <div v-if="overviewLoading" class="pending-skeleton">
        <SkeletonBlock :lines="2" :line-height="44" label="正在加载待处理摘要" />
      </div>
      <div v-else class="pending-grid">
        <RouterLink
          v-for="item in visiblePendingItems"
          :key="item.key"
          class="pending-card"
          :class="`pending-card--${item.severity || 'normal'}`"
          :to="item.url || { name: 'admin' }"
        >
          <span>{{ item.label }}</span>
          <strong>{{ item.count }}</strong>
        </RouterLink>
      </div>
      <button v-if="!overviewLoading && !overview" class="btn" type="button" @click="loadOverview">重新加载</button>
      <p v-else-if="overview && !visiblePendingItems.length" class="meta">当前没有待处理事项。</p>
    </details>

    <nav class="admin-nav-panels" aria-label="管理分区">
      <section v-for="group in adminSectionGroups" :key="group.label" class="admin-nav-group">
        <p class="admin-nav-group-title">{{ group.label }}</p>
        <div class="admin-nav-grid">
          <RouterLink
            v-for="item in group.items"
            :key="item.key"
            :to="buildAdminSectionRoute(item.key)"
            class="admin-nav-link"
            :title="item.description"
            :aria-current="item.key === currentSection ? 'page' : null"
            :class="{ 'admin-nav-link--active': item.key === currentSection }"
          >
            {{ item.label }}
          </RouterLink>
        </div>
      </section>
    </nav>

    <section class="admin-layout">
      <Transition name="aw-swap" mode="out-in">
        <div :key="currentSection" class="admin-section-frame">
          <article v-if="currentSection === 'users'" class="admin-card full">
            <UserManager />
          </article>

          <article v-else-if="currentSection === 'competition-wiki'" class="admin-card full">
            <WikiPageManager />
          </article>

          <article v-else-if="currentSection === 'competition-zone'" class="admin-card full">
            <CompetitionZoneManager />
          </article>

          <article v-else-if="currentSection === 'document-pages'" class="admin-card full">
            <DocumentPageManager />
          </article>

          <article v-else-if="currentSection === 'announcements'" class="admin-card full">
            <AnnouncementManager />
          </article>

          <article v-else-if="currentSection === 'image-gallery'" class="admin-card full admin-card--gallery">
            <ImageGalleryManager />
          </article>

          <article v-else-if="currentSection === 'moments'" class="admin-card full">
            <MomentsManager />
          </article>

          <article v-else-if="currentSection === 'deleted-content'" class="admin-card full">
            <DeletedContentManager />
          </article>

          <article v-else-if="currentSection === 'assistant'" class="admin-card full">
            <AIAssistantManager />
          </article>

          <article v-else-if="currentSection === 'ai-moderation'" class="admin-card full">
            <AIModerationManager />
          </article>

          <article v-else-if="currentSection === 'captcha'" class="admin-card full">
            <CaptchaManager />
          </article>

          <article v-else-if="currentSection === 'invitations'" class="admin-card full">
            <InvitationManager />
          </article>

          <article v-else-if="currentSection === 'pulse'" class="admin-card full">
            <PulseManager />
          </article>

          <article v-else-if="currentSection === 'site-visits' && auth.isSuperAdmin" class="admin-card full">
            <SiteVisitStatsManager />
          </article>

          <article v-else-if="currentSection === 'site-visits'" class="admin-card full">
            <h2>无权查看网站访问量</h2>
            <p class="meta">该审计数据仅超级管理员可见。</p>
          </article>

          <article v-else-if="currentSection === 'events'" class="admin-card full">
            <EventLogManager />
          </article>

          <article v-else-if="currentSection === 'security'" class="admin-card full">
            <SecurityLogManager />
          </article>
        </div>
      </Transition>
    </section>
  </section>
</template>

<script setup>
import { computed, defineAsyncComponent, onMounted, ref, watch } from "vue";
import { RouterLink, useRouter } from "vue-router";

import api from "../services/api";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { safeScrollTo } from "../utils/motion";

const AnnouncementManager = defineAsyncComponent(() => import("../components/admin/AnnouncementManager.vue"));
const AIAssistantManager = defineAsyncComponent(() => import("../components/admin/AIAssistantManager.vue"));
const AIModerationManager = defineAsyncComponent(() => import("../components/admin/AIModerationManager.vue"));
const CaptchaManager = defineAsyncComponent(() => import("../components/admin/CaptchaManager.vue"));
const CompetitionZoneManager = defineAsyncComponent(() => import("../components/admin/CompetitionZoneManager.vue"));
const DeletedContentManager = defineAsyncComponent(() => import("../components/admin/DeletedContentManager.vue"));
const DocumentPageManager = defineAsyncComponent(() => import("../components/admin/DocumentPageManager.vue"));
const EventLogManager = defineAsyncComponent(() => import("../components/admin/EventLogManager.vue"));
const ImageGalleryManager = defineAsyncComponent(() => import("../components/admin/ImageGalleryManager.vue"));
const InvitationManager = defineAsyncComponent(() => import("../components/admin/InvitationManager.vue"));
const MomentsManager = defineAsyncComponent(() => import("../components/admin/MomentsManager.vue"));
const PulseManager = defineAsyncComponent(() => import("../components/admin/PulseManager.vue"));
const SecurityLogManager = defineAsyncComponent(() => import("../components/admin/SecurityLogManager.vue"));
const SiteVisitStatsManager = defineAsyncComponent(() => import("../components/admin/SiteVisitStatsManager.vue"));
const UserManager = defineAsyncComponent(() => import("../components/admin/UserManager.vue"));
const WikiPageManager = defineAsyncComponent(() => import("../components/admin/WikiPageManager.vue"));

const props = defineProps({
  section: {
    type: String,
    default: "users",
  },
});

const router = useRouter();
const auth = useAuthStore();
const ui = useUiStore();
const overview = ref(null);
const overviewLoading = ref(false);

const adminSections = [
  {
    key: "users",
    label: "用户管理",
    description: "筛选用户并执行封禁、恢复、删除和角色调整。",
    routeName: "admin",
  },
  {
    key: "competition-wiki",
    label: "竞赛 Wiki 页面管理",
    description: "管理竞赛 Wiki 标题下级菜单的显示、顺序、隐藏、删除和新增。",
    routeName: "manage-competition-wiki",
  },
  {
    key: "competition-zone",
    label: "赛事资料页面管理",
    description: "管理赛事资料下级菜单入口、顺序、隐藏、删除和新增。",
    routeName: "manage-competition-zone",
  },
  {
    key: "document-pages",
    label: "文档页面管理",
    description: "管理文档页左侧子页面的新增、移动、隐藏、删除和重命名。",
    routeName: "manage-document-pages",
  },
  {
    key: "announcements",
    label: "公告管理",
    description: "发布、定时、撤回和归档站内公告，控制首页、弹窗、横幅与通知。",
    routeName: "manage-announcements",
  },
  {
    key: "image-gallery",
    label: "图库管理",
    description: "上传站内图片、复制 Markdown 链接，并管理回收站。",
    routeName: "manage-image-gallery",
  },
  {
    key: "moments",
    label: "动态社区管理",
    description: "管理实名动态、评论、举报、热门前十、AI 审核和一键关闭。",
    routeName: "manage-moments",
  },
  {
    key: "deleted-content",
    label: "删除内容归档",
    description: "查看站内被删除或隐藏的 Trick、公告、锦标赛等内容快照。",
    routeName: "manage-deleted-content",
  },
  {
    key: "assistant",
    label: "AI 助手管理",
    description: "查看站内直答与模型用量，管理助手入口和每日额度。",
    routeName: "manage-assistant",
  },
  {
    key: "ai-moderation",
    label: "AI 审核管理",
    description: "配置评论、工单、动态和动态评论的 AI 自动审核规则，并查看审核记录。",
    routeName: "manage-ai-moderation",
  },
  {
    key: "captcha",
    label: "验证码管理",
    description: "查看 Turnstile、二次验证配置状态、失败原因、风险 IP 和验证码审计日志。",
    routeName: "manage-captcha",
  },
  {
    key: "invitations",
    label: "邀请管理",
    description: "查看邀请码来源、被邀请用户、手机号验证后的贡献生效与回滚。",
    routeName: "manage-invitations",
  },
  {
    key: "pulse",
    label: "每日签到管理",
    description: "管理每日内容、Codeforces 绑定解绑、活动发券、兑换码与资产流水。",
    routeName: "manage-pulse",
  },
  {
    key: "site-visits",
    label: "网站访问量",
    description: "查看今日、本周、本月与累计访问趋势。",
    routeName: "manage-site-visits",
    superadminOnly: true,
  },
  {
    key: "events",
    label: "操作日志",
    description: "查看站内操作事件并导出日志。",
    routeName: "manage-events",
  },
  {
    key: "security",
    label: "安全日志",
    description: "查看登录与账户安全事件。",
    routeName: "manage-security",
  },
];

const adminSectionKeys = new Set(adminSections.map((item) => item.key));
const adminSectionMap = new Map(adminSections.map((item) => [item.key, item]));

const adminSectionGroups = computed(() => [
  {
    label: "基础管理",
    items: ["users", "competition-wiki", "competition-zone", "document-pages", "announcements", "image-gallery", "moments", "deleted-content", "assistant", "ai-moderation", "pulse", "captcha", "invitations"].map((key) =>
      adminSectionMap.get(key)
    ),
  },
  {
    label: "审计日志",
    items: ["site-visits", "events", "security"]
      .map((key) => adminSectionMap.get(key))
      .filter((item) => item && (!item.superadminOnly || auth.isSuperAdmin)),
  },
]);

function normalizeAdminSection(rawSection) {
  const section = Array.isArray(rawSection) ? rawSection[0] : rawSection;
  if (typeof section !== "string" || !section.trim()) {
    return "users";
  }
  return adminSectionKeys.has(section) ? section : "users";
}

function buildAdminSectionRoute(section) {
  const item = adminSectionMap.get(section);
  return { name: item?.routeName || "admin" };
}

const currentSection = computed(() => normalizeAdminSection(props.section));
const currentSectionConfig = computed(
  () => adminSections.find((item) => item.key === currentSection.value) || adminSections[0]
);
const pendingSummary = computed(() => overview.value?.pending_summary || { total: 0, items: [] });
const visiblePendingItems = computed(() =>
  (pendingSummary.value.items || []).filter((item) => Number(item?.count || 0) > 0)
);

async function loadOverview() {
  overviewLoading.value = true;
  try {
    const { data } = await api.get("/admin/overview/", { params: { pending_only: 1 } });
    overview.value = data || null;
  } catch (error) {
    ui.error(error?.response?.data?.detail || "管理摘要加载失败");
  } finally {
    overviewLoading.value = false;
  }
}

watch(
  () => props.section,
  async (value, previousValue) => {
    const normalized = normalizeAdminSection(value);
    document.title = currentSectionConfig.value.label + " · AlgoWiki 管理台";
    if (value !== normalized) {
      await router.replace(buildAdminSectionRoute(normalized));
      return;
    }
    if (previousValue !== undefined) {
      safeScrollTo({ top: 0 });
    }
  },
  { immediate: true }
);

onMounted(() => {
  loadOverview();
});
</script>

<style scoped>
.admin-shell {
  max-width: 1520px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 200px minmax(0, 1fr);
  grid-template-areas: "nav heading" "nav summary" "nav content";
  grid-template-rows: auto auto 1fr;
  gap: 14px 26px;
  align-items: start;
}
.admin-shell-head { grid-area: heading; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
.admin-shell-copy { min-width: 0; }
.admin-shell-head h1 { font-size: clamp(25px, 2.1vw, 32px); }
.admin-shell-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.admin-shell-actions a { font-size: 14px; }
.meta { color: var(--muted); margin: 4px 0 0; font-size: 14px; }
.admin-picker { display: none; }
.admin-nav-panels {
  grid-area: nav; position: sticky; top: 86px; max-height: calc(100dvh - 104px);
  overflow-y: auto; padding: 4px 10px 12px 0;
}
.admin-nav-grid { display: grid; gap: 2px; }
.admin-nav-group + .admin-nav-group { margin-top: 18px; }
.admin-nav-group-title { margin: 0 0 6px; padding: 0 12px; font-size: 13px; color: var(--muted); }
.admin-nav-link { display: block; font-size: 15px; line-height: 22px; padding: 8px 12px; border-radius: 8px; }
.admin-nav-link:hover { background: var(--surface-strong); }
.admin-nav-link--active { font-weight: 700; background: var(--accent-soft); color: var(--accent); }
.pending-overview { grid-area: summary; width: 100%; }
.pending-overview summary { cursor: pointer; padding: 10px 14px; background: var(--surface-strong); border: 1px solid var(--hairline); border-radius: 10px; font-size: 14px; }
.pending-overview strong { color: var(--accent); font-variant-numeric: tabular-nums; }
.pending-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 8px; margin-top: 9px; }
.pending-card { display: flex; align-items: center; justify-content: space-between; padding: 9px 12px; background: var(--surface); border: 1px solid var(--hairline); border-radius: 8px; font-size: 14px; }
.pending-card:hover { border-color: var(--accent); }
.pending-card--danger strong { color: var(--danger); }
.admin-layout { grid-area: content; }
.admin-layout, .admin-section-frame, .admin-card { min-width: 0; width: 100%; }
.admin-card { border: 1px solid var(--panel-border); border-radius: var(--radius-md); background: var(--surface); padding: 18px; }
.admin-card--gallery { padding: 0; overflow: hidden; }
.admin-card :deep(.table-wrap) { overflow-x: auto; min-width: 0; }
@media (max-width: 1080px) {
  .admin-shell { grid-template-columns: minmax(0,1fr); grid-template-areas: "picker" "heading" "summary" "content"; gap: 12px; }
  .admin-nav-panels { display: none; }
  .admin-picker { display: flex; align-items: center; grid-area: picker; gap: 12px; }
  .admin-picker span { flex: none; font-size: 14px; color: var(--muted); }
  .admin-picker select { flex: 1; min-width: 0; min-height: 42px; }
  .admin-card { padding: 12px; }
}
</style>
