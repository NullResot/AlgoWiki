<template>
  <UApp>
  <div class="app-shell">
    <TopNav v-if="!isAuthLayout" />
    <AnnouncementBanner />
    <ToastStack />
    <ConfirmDialog />
    <CaptchaDialog />
    <ChatAssistantLauncher />
    <main
      class="page-shell"
      :class="{
        'page-shell--flush': isHomeLayout,
        'page-shell--pulse': isPulseLayout,
        'page-shell--auth': isAuthLayout,
      }"
    >
      <RouterView v-slot="{ Component, route: viewRoute }">
        <Transition name="aw-route" @leave="removePreviousView">
          <component :is="Component" :key="resolveRouteViewKey(viewRoute)" />
        </Transition>
      </RouterView>
    </main>
    <footer v-if="!isPulseLayout && !isAuthLayout" class="site-footer">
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
      :visible="showAnnouncement"
      :announcement="activeAnnouncement"
      @close="dismissAnnouncement"
    />
  </div>
  </UApp>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted } from "vue";
import { RouterView, useRoute, useRouter } from "vue-router";
import AnnouncementBanner from "./components/AnnouncementBanner.vue";
import AnnouncementModal from "./components/AnnouncementModal.vue";
import CaptchaDialog from "./components/captcha/CaptchaDialog.vue";
import ChatAssistantLauncher from "./components/ChatAssistantLauncher.vue";
import ConfirmDialog from "./components/ConfirmDialog.vue";
import TopNav from "./components/TopNav.vue";
import ToastStack from "./components/ToastStack.vue";
import { useAnnouncementPopup } from "./composables/useAnnouncementPopup";
import { useAuthStore } from "./stores/auth";
import { useUiStore } from "./stores/ui";
import { resolveSafeRedirect } from "./utils/format";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const ui = useUiStore();
const isHomeLayout = computed(() => route.name === "home");
const isPulseLayout = computed(() => route.name === "pulse");
const isAuthLayout = computed(() => route.path === "/auth");
const { showAnnouncement, activeAnnouncement, dismissAnnouncement } = useAnnouncementPopup(auth);

// Remove the old view in the same render pass so both layouts never occupy the page.
function removePreviousView(_element, done) {
  done();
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
  window.removeEventListener("algowiki:auth-invalid", handleInvalidToken);
});
</script>

<style scoped>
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
  color: var(--ui-text-muted);
  font-size: 12px;
  line-height: 1.5;
  text-decoration: none;
  transition: color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.site-footer__record:hover {
  color: var(--ui-text-muted);
  text-decoration: underline;
}

@media (max-width: 960px) {
  .site-footer {
    padding: 0 12px 14px;
  }
}
.page-shell--auth { width: 100%; max-width: none; min-height: 100vh; margin: 0; padding: 0; }
</style>
