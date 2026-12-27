<template>
  <section class="admin-shell">
    <FieldSelect class="section-picker" aria-label="切换管理分区" :model-value="currentSection"
      :items="adminSectionGroups.flatMap(group => group.items.map(item => ({ label: item.label, value: item.key })))"
      @change="router.push(buildAdminSectionRoute($event))" />
    <nav class="admin-nav-panels" aria-label="管理分区">
      <label class="admin-search">
        <UIcon name="i-lucide-search" />
        <input v-model="navQuery" type="search" placeholder="查找管理分区" aria-label="查找管理分区" @keydown.esc="navQuery = ''" />
      </label>
      <p v-if="!filteredGroups.length" class="meta">未找到匹配的分区</p>
      <section v-for="group in filteredGroups" :key="group.label" class="admin-nav-group">
        <p class="admin-nav-group-title">{{ group.label }}</p>
        <div class="admin-nav-grid">
          <RouterLink
            v-for="item in group.items"
            :key="item.key"
            :to="buildAdminSectionRoute(item.key)"
            class="admin-nav-link" :title="item.description" :aria-current="item.key === currentSection ? 'page' : undefined"
            :class="{ 'admin-nav-link--active': item.key === currentSection }"
          >
            <div class="admin-nav-top">
              <component :size="16" :is="sectionIcons[item.key] || IconSettings2" /><strong>{{ item.label }}</strong>
            </div>

          </RouterLink>
        </div>
      </section>
    </nav>


    <div class="admin-main">
    <header class="admin-card admin-shell-head">
      <div class="admin-shell-copy">

        <div class="workspace-label"><UIcon name="i-lucide-panels-top-left" />站点管理</div>
        <h1>{{ currentSectionConfig.label }}</h1>
      </div>
      <div class="admin-shell-actions">
        <UButton to="/admin/" external target="_blank" variant="outline" color="neutral" trailing-icon="i-lucide-arrow-up-right">Django 后台</UButton>
      </div>
    </header>

    <section class="admin-card pending-overview" aria-live="polite">
      <div class="pending-overview-head">
        <UIcon :name="pendingSummary.total ? 'i-lucide-inbox' : 'i-lucide-circle-check'" />
        <h2>{{ overviewLoading && !overview ? '正在加载待办' : !overview ? '待办加载失败' : pendingSummary.total ? '待处理事项' : '暂无待处理事项' }}</h2>
        <UBadge v-if="pendingSummary.total" variant="soft">{{ pendingSummary.total }} 项</UBadge>
        <UButton variant="ghost" color="neutral" size="sm" icon="i-lucide-refresh-cw" aria-label="刷新待办" title="刷新待办"
          :loading="overviewLoading" @click="loadOverview" />
      </div>
      <div v-if="visiblePendingItems.length" class="pending-grid">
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

    </section>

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
    </div>
  </section>
</template>

<script setup>
import { Activity as IconActivity, BookOpen as IconBookOpen, Bot as IconBot, ChartColumn as IconChartColumn, Files as IconFiles, History as IconHistory, Images as IconImages, LockKeyhole as IconLockKeyhole, Mail as IconMail, Megaphone as IconMegaphone, MessagesSquare as IconMessagesSquare, ScanText as IconScanText, Settings2 as IconSettings2, ShieldCheck as IconShieldCheck, Trash2 as IconTrash2, Trophy as IconTrophy, Users as IconUsers } from "@lucide/vue";
const sectionIcons = {
  users: IconUsers, "competition-wiki": IconBookOpen,
  "competition-zone": IconTrophy, "document-pages": IconFiles,
  announcements: IconMegaphone, "image-gallery": IconImages,
  moments: IconMessagesSquare, "deleted-content": IconTrash2,
  assistant: IconBot, "ai-moderation": IconScanText,
  captcha: IconShieldCheck, invitations: IconMail,
  pulse: IconActivity, "site-visits": IconChartColumn,
  events: IconHistory, security: IconLockKeyhole,
};

import { computed, onMounted, ref, watch } from "vue";
import { RouterLink, useRouter } from "vue-router";

import api from "../services/api";

import AnnouncementManager from "../components/admin/AnnouncementManager.vue";
import AIAssistantManager from "../components/admin/AIAssistantManager.vue";
import AIModerationManager from "../components/admin/AIModerationManager.vue";
import CaptchaManager from "../components/admin/CaptchaManager.vue";
import CompetitionZoneManager from "../components/admin/CompetitionZoneManager.vue";
import DeletedContentManager from "../components/admin/DeletedContentManager.vue";
import DocumentPageManager from "../components/admin/DocumentPageManager.vue";
import EventLogManager from "../components/admin/EventLogManager.vue";
import ImageGalleryManager from "../components/admin/ImageGalleryManager.vue";
import InvitationManager from "../components/admin/InvitationManager.vue";
import MomentsManager from "../components/admin/MomentsManager.vue";
import PulseManager from "../components/admin/PulseManager.vue";
import SecurityLogManager from "../components/admin/SecurityLogManager.vue";
import SiteVisitStatsManager from "../components/admin/SiteVisitStatsManager.vue";
import UserManager from "../components/admin/UserManager.vue";
import WikiPageManager from "../components/admin/WikiPageManager.vue";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { safeScrollTo } from "../utils/motion";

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
    label: "赛事专区页面管理",
    description: "管理赛事专区下级菜单入口、顺序、隐藏、删除和新增。",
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
    description: "管理 AI 模型配置、调用限制和展示开关。",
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
    items: ["users", "invitations", "pulse", "captcha"].map((key) =>
      adminSectionMap.get(key)
    ),
  },
  {
    label: "内容管理",
    items: ["competition-wiki", "competition-zone", "document-pages", "announcements", "image-gallery", "moments", "deleted-content"].map(key => adminSectionMap.get(key)),
  },
  {
    label: "智能助手",
    items: ["assistant", "ai-moderation"].map(key => adminSectionMap.get(key)),
  },
  {
    label: "审计日志",
    items: ["site-visits", "events", "security"]
      .map((key) => adminSectionMap.get(key))
      .filter((item) => item && (!item.superadminOnly || auth.isSuperAdmin)),
  },
]);

const navQuery = ref("");
const filteredGroups = computed(() => {
  const term = navQuery.value.trim().toLowerCase();
  if (!term) return adminSectionGroups.value;
  return adminSectionGroups.value.map(group => ({
    ...group,
    items: group.items.filter(item => [group.label, item.label, item.key]
      .some(text => text.toLowerCase().includes(term))),
  })).filter(group => group.items.length);
});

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
    const { data } = await api.get("/admin/overview/");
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
    if (value !== normalized) {
      await router.replace(buildAdminSectionRoute(normalized));
      return;
    }
    if (previousValue !== undefined) {
      navQuery.value = "";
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
  display: grid;
  gap: 16px;
}

.admin-card {
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-2xl);
  background: var(--ui-bg);
  box-shadow: var(--shadow-sm);
  padding: 16px;
}

.admin-card--gallery {
  padding: 0;
  overflow: hidden;
}

.admin-shell-head {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 16px;
  align-items: start;
}

.admin-shell-copy {
  min-width: 0;
  display: grid;
  gap: 4px;
}

.admin-kicker {
  margin: 0 0 4px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--ui-primary);
}

.admin-shell-head h1 {
  margin: 0;
  font-size: clamp(32px, 4vw, 42px);
}

.admin-shell-note,
.meta {
  margin: 0;
  color: var(--ui-text-muted);
}

.admin-shell-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
}

.pending-overview {
  display: grid;
  gap: 14px;
}

.pending-overview-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
}

.pending-overview h2 {
  margin: 0 0 4px;
  color: var(--ui-text-highlighted);
  font-size: 24px;
}

.pending-total {
  min-width: 118px;
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-xl);
  background: var(--ui-bg);
  padding: 10px 12px;
  display: grid;
  gap: 4px;
  text-align: right;
}

.pending-total span {
  color: var(--ui-text-muted);
  font-size: 12px;
}

.pending-total strong {
  color: var(--ui-text-highlighted);
  font-size: 28px;
  line-height: 1;
}

.pending-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
}

.pending-card {
  border: 1px solid var(--ui-border);
  border-radius: 13px;
  background: var(--ui-bg);
  color: inherit;
  text-decoration: none;
  padding: 11px 12px;
  display: grid;
  gap: 6px;
  transition:
    border-color 0.18s ease,
    transform 0.18s ease,
    background 0.18s ease;
}

.pending-card:hover {
  transform: translateY(-1px);
  border-color: color-mix(in srgb, var(--ui-primary) 30%, var(--ui-border));
  background: color-mix(in srgb, var(--ui-primary) 8%, var(--ui-bg));
}

.pending-card span {
  color: var(--ui-text-muted);
  font-size: 13px;
}

.pending-card strong {
  color: var(--ui-text-highlighted);
  font-size: 22px;
  font-variant-numeric: tabular-nums;
}

.pending-skeleton {
  min-height: 102px;
  display: grid;
  align-content: center;
}

.admin-section-frame {
  min-width: 0;
}

.pending-card--warning {
  border-color: color-mix(in srgb, #f59e0b 32%, var(--ui-border));
  background: color-mix(in srgb, #f59e0b 6%, var(--ui-bg-muted));
}

.pending-card--danger {
  border-color: color-mix(in srgb, var(--ui-error) 36%, var(--ui-border));
  background: color-mix(in srgb, var(--ui-error) 7%, var(--ui-bg-muted));
}

.admin-shell {grid-template-columns:218px minmax(0,1fr);column-gap:36px;align-items:start;}
.admin-nav-panels {grid-column:1;grid-row:1;position:sticky;top:calc(var(--header-height) + 18px);max-height:calc(100vh - var(--header-height) - 36px);overflow:auto;scrollbar-width:thin;padding-right:14px;border-right:1px solid var(--ui-border);}
.admin-nav-group + .admin-nav-group {margin-top:22px;}
.admin-nav-group-title {margin:0 10px 8px;font-size:13px;font-weight:600;color:var(--ui-text-highlighted);}
.admin-nav-grid {display:grid;gap:2px;}
.admin-nav-link {display:block;padding:8px 10px;color:var(--ui-text-muted);border-radius:var(--radius-md);}
.admin-nav-link:hover {background:var(--ui-bg-muted);}
.admin-nav-link--active {background:var(--ui-bg-accented);color:var(--ui-primary);}
.admin-nav-top {display:flex;align-items:center;gap:10px;}
.admin-nav-top strong {font-size:14px;font-weight:500;}
.admin-shell .admin-shell-head {border:0;padding:0;align-items:center;}
.admin-shell-head h1 {font-size:28px;}
.admin-layout,.admin-section-frame,.admin-layout .full {min-width:0;}
.admin-card :deep(.toolbar) {gap:10px;}
@media(max-width:960px){
 .admin-shell {grid-template-columns:minmax(0,1fr);}
 .admin-nav-panels {position:static;display:flex;gap:12px;grid-row:2;border:0;border-bottom:1px solid var(--ui-border);padding:0 0 12px;}
 .admin-nav-group + .admin-nav-group {margin:0;}
 .admin-nav-group-title {display:none;}
 .admin-nav-grid {display:flex;white-space:nowrap;}
 .admin-shell .pending-overview {grid-row:3;}
}
.admin-layout {
  display: grid;
}

.full {
  width: 100%;
}

@media (max-width: 900px) {
  .admin-shell-head {
    grid-template-columns: 1fr;
  }

  .pending-overview-head {
    flex-direction: column;
  }

  .pending-total {
    width: 100%;
    text-align: left;
  }
}

.admin-shell .admin-card {box-shadow:none;border-radius:var(--radius-md);}
.admin-shell .admin-shell-head {border:0;}
.admin-shell .admin-layout {grid-template-columns:minmax(0,1fr);}
.admin-shell .admin-layout :deep(:is(.manager-stack,.panel,.section-block,.table-shell,.records-table,.form-grid,.panel-wide,.admin-section-frame)) {min-width:0;max-width:100%;}
.admin-layout :deep(.admin-card.full) {overflow-x:auto;}
.admin-layout :deep(.toolbar) {display:flex;flex-wrap:wrap;align-items:center;}
.admin-layout :deep(.toolbar .field-select) {width:auto;flex:0 1 auto;padding:8px 12px;min-width:132px;font-size:14px;}
.admin-layout :deep(.toolbar input.input) {flex:1 1 200px;width:auto;padding:8px 12px;min-width:0;font-size:14px;}
.admin-layout :deep(.section-head h2) {font-size:20px;}
.admin-layout :deep(.meta) {margin-block:6px;}
.admin-shell .pending-overview {gap:8px;background:var(--ui-bg-muted);border:0;}
.pending-overview-head h2 {font-size:18px;}
@media(max-width:640px){
 .admin-layout :deep(.toolbar .field-select) {flex:1;max-width:100%;}
 .admin-layout :deep(.section-head) {flex-wrap:wrap;}
}

.admin-shell {max-width:1480px;margin:auto;row-gap:18px;}
.admin-shell .admin-shell-head {grid-template-columns:minmax(0,1fr) auto;}
.admin-shell .pending-overview {padding:12px 16px;border:1px solid var(--ui-border);border-radius:var(--radius-lg);}
.pending-overview .pending-overview-head {display:flex;flex-direction:row;align-items:center;justify-content:flex-start;gap:9px;color:var(--ui-primary);}
.pending-overview .pending-overview-head h2 {font-size:14px;color:var(--ui-text);font-weight:500;}
.admin-layout .admin-card.full:not(.admin-card--gallery) {padding:22px;border-radius:var(--radius-xl);}
.admin-layout :deep(.toolbar .field-shell) {flex:1 1 210px;min-width:0;}
.admin-layout :deep(.toolbar .field-shell input.input) {width:100%;height:36px;}
.admin-layout :deep(.toolbar .field-select) {min-height:36px;}
.admin-shell > .section-picker {display:none;}
@media(max-width:960px){
 .admin-shell .admin-nav-panels {display:none;}
 .admin-shell > .section-picker {display:flex;grid-row:1;}
 .admin-shell .admin-shell-head h1 {font-size:23px;}
 .admin-layout .admin-card.full:not(.admin-card--gallery) {padding:14px;}
}

.admin-main {min-width:0;display:grid;grid-template-columns:minmax(0,1fr);gap:18px}
.admin-shell .admin-shell-head {background:transparent}
.admin-search {display:flex;align-items:center;gap:8px;padding:0 10px;height:36px;color:var(--ui-text-muted);border:1px solid var(--ui-border);background:var(--ui-bg);border-radius:9px;margin:2px 2px 20px}
.admin-search input {width:100%;min-width:0;outline:none;background:transparent;border:0;font:inherit;font-size:14px;color:var(--ui-text)}
.admin-search:focus-within {outline:2px solid var(--ui-primary)}
.admin-nav-panels {overscroll-behavior:contain;scrollbar-gutter:stable}
.admin-nav-panels .admin-nav-link {border-radius:8px;min-height:36px}
.admin-nav-panels .admin-nav-link--active {color:var(--ui-primary-text);background:var(--ui-color-primary-50)}
.admin-nav-link--active strong {font-weight:600}
.admin-nav-group + .admin-nav-group {margin-top:16px}
.admin-main .pending-overview {padding:8px 14px;background:var(--ui-bg);grid-row:auto}
.pending-overview-head button {margin-left:auto}
.pending-overview .pending-grid {display:flex;flex-wrap:wrap;gap:8px;padding-bottom:6px}
.pending-grid .pending-card {display:flex;align-items:center;gap:10px;padding:6px 10px;border-radius:8px}
.pending-grid .pending-card strong {font-size:14px}
.admin-layout :deep(.table-shell) {overflow-x:auto;scrollbar-width:thin}
.admin-layout :deep(.section-head h2) {font-size:18px;line-height:1.45}
@media(max-width:960px){
 .admin-main {gap:12px}
 .admin-shell .admin-main .pending-overview {grid-row:auto}
 .admin-shell .admin-shell-head {gap:8px}
 .admin-shell .admin-main .admin-layout {grid-row:auto}
}
</style>
