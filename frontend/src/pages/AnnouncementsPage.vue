<template>
  <section class="announcement-page">
    <header class="announcement-page-head">
      <h1><Megaphone :size="24" />站内公告</h1>
      <RouterLink v-if="auth.isManager" class="btn btn-accent" :to="{ name: 'manage-announcements' }">
        管理公告
      </RouterLink>
    </header>

    <SkeletonBlock
      v-if="loading && !announcements.length"
      :lines="5"
      :line-height="18"
      label="正在加载公告"
    />

    <EmptyErrorState
      v-else-if="loadError && !announcements.length"
      tone="error"
      title="公告加载失败"
      :description="loadError"
      action-label="重新加载"
      :busy="loading"
      @action="loadAllAnnouncements"
    />

    <EmptyErrorState
      v-else-if="announcements.length === 0"
      title="暂无公告"
      description="当前没有生效中的站内公告，后续发布后将显示在这里。"
    />

    <section v-else ref="listRef" class="announcement-list">
      <p v-if="missingTarget" role="status" class="meta">这条公告已失效或暂不可见。你可以查看以下公告。</p>
      <article v-for="item in announcements" :id="getAnnouncementElementId(item.id)" :key="item.id">
        <time :datetime="item.created_at" class="tabular-nums">{{ formatDate(item.created_at) }}</time>
        <div class="notice">
          <h2>
            <button type="button" :aria-expanded="focusedAnnouncementId === item.id"
              :aria-controls="'body-' + item.id" @click="toggle(item.id)">
              <UBadge v-if="item.level === 'emergency' || item.level === 'important'" variant="soft"
                :color="item.level === 'emergency' ? 'error' : 'warning'">{{ item.level === "emergency" ? "紧急" : "重要" }}</UBadge>
              <span>{{ item.title }}</span>
              <ChevronDown :size="18" />
            </button>
          </h2>
          <p v-if="item.summary && item.summary.trim() !== item.content_md?.trim()" class="summary">{{ item.summary }}</p>
          <div v-show="focusedAnnouncementId === item.id" :id="'body-' + item.id">
            <section class="markdown" v-html="item._renderedHtml"></section>
            <footer>
              <span>{{ item.created_by?.username || "官方发布" }} · {{ formatDateTime(item.created_at) }}</span>
              <button type="button" @click="copyLink(item.id)"><Link2 :size="15" />复制链接</button>
            </footer>
          </div>
        </div>
      </article>
    </section>
  </section>
</template>

<script setup>
import { nextTick, onMounted, ref, watch } from "vue";
import { ChevronDown, Link2, Megaphone } from "@lucide/vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import EmptyErrorState from "../components/EmptyErrorState.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { useMarkdownCodeCopy } from "../composables/useMarkdownCodeCopy";
import { useRequestControllers } from "../composables/useRequestControllers";
import api, { isRequestCanceled } from "../services/api";
import { renderMarkdown } from "../services/markdown";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { extractApiError, formatDate, formatDateTime } from "../utils/format";
import { safeScrollIntoView } from "../utils/motion";

const route = useRoute();
const router = useRouter();
const missingTarget = ref(false);
const auth = useAuthStore();
const ui = useUiStore();
const requests = useRequestControllers();

const listRef = ref(null);
const loading = ref(false);
const loadError = ref("");
const announcements = ref([]);
const focusedAnnouncementId = ref(null);
const hasInitialized = ref(false);

useMarkdownCodeCopy(listRef, announcements);

function nextPageFromUrl(value) {
  if (!value) return null;
  try {
    const parsed = new URL(value, window.location.origin);
    const page = Number(parsed.searchParams.get("page"));
    return Number.isFinite(page) && page > 0 ? page : null;
  } catch {
    return null;
  }
}

function normalizeAnnouncementId(value) {
  const parsed = Number(String(value || "").trim());
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
}

function getAnnouncementElementId(id) {
  return `announcement-${id}`;
}

async function toggle(id) {
  focusedAnnouncementId.value = focusedAnnouncementId.value === id ? null : id;
  await nextTick();
  const article = document.getElementById(getAnnouncementElementId(id));
  if (article && article.getBoundingClientRect().top < 72) {
    safeScrollIntoView(article, { behavior: "instant", block: "start" });
  }
}

async function copyLink(id) {
  const { href } = router.resolve({ name: "announcements", query: { announcement: String(id) } });
  const url = new URL(href, window.location.href).href;
  try {
    await navigator.clipboard.writeText(url);
    ui.success("已复制公告链接");
  } catch {
    ui.info(url, "公告链接", 8000);
  }
}

async function focusAnnouncementFromRoute() {
  const targetId = normalizeAnnouncementId(route.query.announcement);
  missingTarget.value = !!targetId && !announcements.value.some(item => item.id === targetId);
  focusedAnnouncementId.value = !targetId || missingTarget.value ? announcements.value[0]?.id : targetId;
  if (!targetId || missingTarget.value || targetId === announcements.value[0]?.id) return;
  await nextTick();
  const element = document.getElementById(getAnnouncementElementId(targetId));
  if (!element) return;
  safeScrollIntoView(element, { behavior: "instant", block: "start" });
}

async function loadAllAnnouncements() {
  const controller = requests.replace("announcements");
  loading.value = true;
  loadError.value = "";
  try {
    const rows = [];
    let page = 1;
    while (page) {
      const { data } = await api.get("/announcements/", {
        params: { page },
        signal: controller.signal,
      });
      if (!requests.isCurrent("announcements", controller)) return;
      if (Array.isArray(data)) {
        rows.push(...data);
        break;
      }
      const items = Array.isArray(data?.results) ? data.results : [];
      rows.push(...items);
      page = nextPageFromUrl(data?.next);
    }

    announcements.value = rows
      .sort((a, b) => {
        const priorityDelta = Number(b.priority || 0) - Number(a.priority || 0);
        if (priorityDelta !== 0) return priorityDelta;
        const aTs = Date.parse(a?.created_at || "");
        const bTs = Date.parse(b?.created_at || "");
        return (Number.isNaN(bTs) ? 0 : bTs) - (Number.isNaN(aTs) ? 0 : aTs);
      })
      .map((item) => ({
        ...item,
        _renderedHtml: renderMarkdown(item.content_md || ""),
      }));
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("announcements", controller)) {
      return;
    }
    const msg = extractApiError(error, "公告加载失败，请稍后重试");
    loadError.value = msg;
    if (!announcements.value.length) {
      ui.error(msg);
    }
  } finally {
    if (requests.release("announcements", controller)) {
      loading.value = false;
    }
  }

  await focusAnnouncementFromRoute();
}

watch(
  () => auth.isManager,
  async () => {
    if (!hasInitialized.value) return;
    await loadAllAnnouncements();
  }
);

watch(
  () => route.query.announcement,
  async () => {
    await focusAnnouncementFromRoute();
  }
);

onMounted(async () => {
  await loadAllAnnouncements();
  hasInitialized.value = true;
});
</script>

<style scoped>
.announcement-page {max-width:940px;margin:0 auto;padding:36px 12px 72px;}
.announcement-page-head,h1,button,footer {display:flex;align-items:center;gap:10px;}
.announcement-page-head,footer {justify-content:space-between;}
.announcement-page-head {padding-bottom:22px;border-bottom:1px solid var(--ui-border);}
h1 {font-size:clamp(24px,3vw,32px);letter-spacing:-.03em;}
h1 svg {color:var(--ui-primary-text);}
article {
  display:grid;
  grid-template-columns:140px minmax(0,1fr);
  gap:24px;
  scroll-margin-top:92px;
}
time {font-size:14px;color:var(--ui-text-muted);padding-top:30px;}
.notice {position:relative;padding:24px 0 24px 32px;border-left:1px solid var(--ui-border);}
.notice::before {
  position:absolute;content:"";top:36px;left:-5px;width:9px;height:9px;
  border-radius:50%;background:var(--ui-border-accented);box-shadow:0 0 0 5px var(--ui-bg);
}
.notice:has([aria-expanded="true"])::before {background:var(--ui-primary);box-shadow:0 0 0 5px var(--ui-color-primary-50);}
button {border:0;background:none;color:inherit;font:inherit;padding:0;cursor:pointer;}
h2 {font-size:20px;line-height:1.5;}
h2 button {width:100%;text-align:left;overflow-wrap:anywhere;}
h2 svg {margin-left:auto;flex:none;color:var(--ui-text-muted);}
[aria-expanded="true"] svg {transform:rotate(180deg);}
button:hover,button:hover svg {color:var(--ui-primary-text);}
.summary {margin:8px 0 0;color:var(--ui-text-muted);font-size:14px;line-height:1.7;}
.markdown {margin:18px 0;font-size:16px;overflow-wrap:anywhere;}
footer {padding-top:14px;border-top:1px solid var(--ui-border);font-size:13px;color:var(--ui-text-muted);}
footer button {flex:none;gap:5px;}
@media(max-width:680px){
  .announcement-page {padding:22px 4px;}
  article {display:block;padding:20px 0;border-bottom:1px solid var(--ui-border);}
  time {font-size:12px;}
  .notice {padding:6px 0 0;border:none;}
  .notice::before {display:none;}
  h2 {font-size:18px;}
  footer {flex-wrap:wrap;}
}
</style>
