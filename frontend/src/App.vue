<template>
  <div class="app-shell" :class="`app-shell--${theme.currentTheme}`">
    <a class="skip-content" href="#main-content">跳到正文</a>
    <TopNav />
    <aside v-if="assetWarning && route.name" role="alert" class="asset-warning">
      <span>{{ assetWarning.partial ? "部分内容未加载。请先保存正在编辑的内容，再重新加载。" : "页面未能加载。请检查网络后重试。" }}</span>
      <button class="btn" type="button" @click="assetWarning.retry()">重新加载</button>
      <a href="/">返回首页</a>
      <button class="dismiss" type="button" @click="dismissAssetWarning">稍后处理</button>
    </aside>
    <AnnouncementBanner
      ref="bannerRef"
      v-if="route.name && !isPulseLayout && route.name !== 'auth'"
      :candidate="inlineAnnouncement"
      :banner="banner"
      :checking-candidate="checkingAnnouncement"
      @open="showAnnouncement = true"
      @acknowledge="dismissAnnouncement"
    />
    <ToastStack />
    <ConfirmDialog />
    <CaptchaDialog />
    <main
      id="main-content"
      tabindex="-1"
      class="page-shell"
      :class="{
        'page-shell--flush': isHomeLayout,
        'page-shell--pulse': isPulseLayout,
        'page-shell--reading': ['wiki', 'article', 'competitions'].includes(route.name),
      }"
    >
      <section v-if="assetWarning && !route.name" class="asset-warning asset-unavailable" role="alert">
        <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M20 10a8 8 0 0 0-14-3L3 10m0-5v5h5M4 14a8 8 0 0 0 14 3l3-3m0 5v-5h-5" />
        </svg>
        <h1>暂时打不开这个页面</h1>
        <p>请检查网络连接后重试。重新加载会保留当前网址中的筛选条件。</p>
        <button class="btn btn-accent" type="button" @click="assetWarning.retry()">重新加载</button>
        <a href="/">返回首页</a>
      </section>
      <RouterView v-else v-slot="{ Component, route: viewRoute }">
        <Transition name="aw-route" mode="out-in" :css="viewRoute.meta.animateRoute === true">
          <component :is="Component" :key="resolveRouteViewKey(viewRoute) + '-' + (auth.user?.id || 'guest')" />
        </Transition>
      </RouterView>
    </main>
    <BackToTop v-if="!isPulseLayout" />
    <footer v-if="route.name && !isPulseLayout" class="site-footer">
      <a
        class="site-footer__record"
        href="https://beian.miit.gov.cn/"
        target="_blank"
        rel="noopener noreferrer"
      >
        鲁ICP备2026012550号-1
      </a>
    </footer>
    <AnnouncementModal
      v-if="showAnnouncement"
      :visible="showAnnouncement"
      :announcement="activeAnnouncement"
      @close="closeAnnouncement"
    />
  </div>
</template>

<script setup>
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterView, useRoute, useRouter } from "vue-router";
import { assetWarning } from "./router";
import AnnouncementBanner from "./components/AnnouncementBanner.vue";
import BackToTop from "./components/BackToTop.vue";
import CaptchaDialog from "./components/captcha/CaptchaDialog.vue";
import ConfirmDialog from "./components/ConfirmDialog.vue";
import TopNav from "./components/TopNav.vue";
import ToastStack from "./components/ToastStack.vue";
import { useAnnouncementPopup } from "./composables/useAnnouncementPopup";
import { useAuthStore } from "./stores/auth";
import { useThemeStore } from "./stores/theme";
import { useUiStore } from "./stores/ui";
import { resolveSafeRedirect } from "./utils/format";

const AnnouncementModal = defineAsyncComponent(() => import("./components/AnnouncementModal.vue"));
function dismissAssetWarning() {
  assetWarning.value = null;
}
const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const theme = useThemeStore();
const ui = useUiStore();
watch(() => auth.user?.id, (current, previous) => {
  if (previous && previous !== current) ui.dismissAccountMessages();
}, { flush: "sync" });
const isHomeLayout = computed(() => route.name === "home");
const isPulseLayout = computed(() => route.name === "pulse");
const { showAnnouncement, activeAnnouncement, inlineAnnouncement, banner, checkingAnnouncement, dismissAnnouncement } = useAnnouncementPopup(auth);

const bannerRef = ref(null);
function closeAnnouncement() {
  if (inlineAnnouncement.value) bannerRef.value?.dismissBanner(false);
  dismissAnnouncement();
}

function resolveRouteViewKey(viewRoute) {
  const name = String(viewRoute?.name || viewRoute?.path || "view");
  if (name.startsWith("manage")) return "admin-shell";
  if (name.startsWith("review") && name !== "review-revision") return "review-shell";
  if (name.startsWith("profile")) return "profile-shell";
  if (name === "extra") return `extra-${String(viewRoute?.params?.slug || "")}`;
  if (name === "article") return `article-${String(viewRoute?.params?.id || "")}`;
  if (name === "pulse-discussion-detail") return `pulse-discussion-${String(viewRoute?.params?.date || "")}`;
  return name;
}

theme.init();
const stopPulseThemeWatch = watch(
  isPulseLayout,
  (isPulse) => {
    document.documentElement.classList.toggle("pulse-route-active", isPulse);
    if (isPulse) theme.beginTemporaryTheme("midnight");
    else theme.endTemporaryTheme();
  },
  { immediate: true, flush: "sync" }
);

function handleInvalidToken() {
  const wasAuthenticated = auth.isAuthenticated;
  auth.clearAuth();
  if (!wasAuthenticated) return;
  ui.info("登录状态已过期，请重新登录。", "登录提醒");
  if (route.meta?.requiresAuth || route.meta?.requiresManager || route.meta?.requiresSuperAdmin) {
    const redirect = resolveSafeRedirect(route.fullPath);
    router.push({ name: "auth", query: redirect ? { redirect } : undefined });
  }
}

onMounted(() => {
  window.addEventListener("algowiki:auth-invalid", handleInvalidToken);
});

onBeforeUnmount(() => {
  stopPulseThemeWatch();
  document.documentElement.classList.remove("pulse-route-active");
  theme.endTemporaryTheme();
  window.removeEventListener("algowiki:auth-invalid", handleInvalidToken);
});
</script>

<style scoped>
.skip-content {
  position: fixed;
  top: 8px;
  left: 12px;
  z-index: 3000;
  padding: 8px 12px;
  color: var(--text);
  background: var(--surface-strong);
  transform: translateY(-160%);
}
.skip-content:focus { transform: none; }
.page-shell:focus { outline: none; }

.app-shell {
  display: flex;
  min-height: 100vh;
  flex-direction: column;
}

.asset-warning {
  display: flex;
  justify-content: center;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 16px;
  padding: 12px 16px;
  color: var(--text-strong);
  background: var(--surface-soft);
  border-bottom: 1px solid var(--panel-border);
}
.asset-warning a, .asset-warning .dismiss {
  color: var(--accent);
  font: inherit;
  font-weight: 600;
  text-decoration: underline;
}
.asset-warning .dismiss {
  background: none;
  border: 0;
  cursor: pointer;
  min-height: 40px;
}

.asset-unavailable {
  max-width: 520px;
  margin: clamp(28px, 10vh, 100px) auto;
  padding: clamp(26px, 5vw, 48px);
  text-align: center;
  gap: 15px 24px;
  background: var(--surface);
  border: 1px solid var(--panel-border);
  border-radius: var(--radius-lg);
}
.asset-unavailable svg { color: var(--accent); }
.asset-unavailable h1, .asset-unavailable p { width: 100%; margin: 0; }
.asset-unavailable h1 { font-size: clamp(21px, 4vw, 28px); }
.asset-unavailable p { color: var(--text-soft); line-height: 1.7; margin-bottom: 9px; }

.page-shell {
  flex: 1 0 auto;
}

/* Do not paint a footer in the middle of a chapter while its text is loading. */
.page-shell--reading {
  min-height: calc(100vh - 58px);
  min-height: calc(100svh - 58px);
}

.page-shell--pulse {
  padding: 0;
}

@media (min-width: 1121px) {
  .page-shell--pulse {
    flex: 0 0 auto;
    width: 100%;
    height: calc(100dvh - 72px);
    min-height: 0;
    overflow: hidden;
  }
}

.site-footer {
  display: flex;
  justify-content: center;
  padding: 0 16px 18px;
}

.site-footer__record {
  color: var(--text-quiet);
  font-size: 12px;
  line-height: 1.5;
  text-decoration: none;
  transition: color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.site-footer__record:hover {
  color: var(--text-soft);
  text-decoration: underline;
}

@media (max-width: 960px) {
  .site-footer {
    padding: 0 12px 14px;
  }
}
</style>
