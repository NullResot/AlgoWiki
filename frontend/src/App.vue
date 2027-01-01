<template>
  <div class="app-shell" :class="`app-shell--${theme.currentTheme}`">
    <a class="skip-content" href="#main-content">跳到正文</a>
    <TopNav />
    <AnnouncementBanner
      ref="bannerRef"
      v-if="route.name && !isPulseLayout && route.name !== 'auth'"
      :candidate="inlineAnnouncement"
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
      }"
    >
      <RouterView v-slot="{ Component, route: viewRoute }">
        <Transition name="aw-route" mode="out-in">
          <component :is="Component" :key="resolveRouteViewKey(viewRoute) + '-' + (auth.user?.id || 'guest')" />
        </Transition>
      </RouterView>
    </main>
    <BackToTop v-if="!isPulseLayout" />
    <footer v-if="!isPulseLayout" class="site-footer">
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
const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const theme = useThemeStore();
const ui = useUiStore();
const isHomeLayout = computed(() => route.name === "home");
const isPulseLayout = computed(() => route.name === "pulse");
const { showAnnouncement, activeAnnouncement, inlineAnnouncement, dismissAnnouncement } = useAnnouncementPopup(auth);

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

.page-shell {
  flex: 1 0 auto;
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
