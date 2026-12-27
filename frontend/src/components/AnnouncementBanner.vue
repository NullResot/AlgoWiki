<template>
  <Transition name="aw-collapse">
    <div v-if="visible && announcement" class="announcement-banner" role="region" aria-label="站内重要公告">
      <UButton variant="ghost" color="neutral" class="banner-main" type="button" aria-haspopup="dialog" @click="preview = announcement">
        <Megaphone :size="16" />
        <span class="banner-level" :class="`banner-level--${announcement.level || 'normal'}`">
          {{ levelLabel }}
        </span>
        <strong>{{ announcement.title }}</strong>
        <span v-if="announcement.summary" class="banner-summary">{{ announcement.summary }}</span>
      </UButton>
      <UButton variant="ghost" color="neutral" class="banner-close" type="button" aria-label="关闭公告横幅" @click="dismissBanner"><X :size="16" /></UButton>
    </div>
  </Transition>
  <AnnouncementModal preview :visible="!!preview" :announcement="preview" @close="preview = null" />
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { Megaphone, X } from "@lucide/vue";
import AnnouncementModal from "./AnnouncementModal.vue";

import api from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";

const auth = useAuthStore();
const preview = ref(null);
const ui = useUiStore();
const announcement = ref(null);
const dismissedKey = ref("");

const visible = computed(() => {
  if (!announcement.value?.id) return false;
  return dismissedKey.value !== storageKey(announcement.value.id);
});

const levelLabel = computed(() => {
  const labels = {
    emergency: "紧急",
    important: "重要",
    normal: "公告",
    low: "公告",
  };
  return labels[announcement.value?.level] || "公告";
});

function storageKey(id) {
  const mode = auth.isAuthenticated ? `user_${auth.user?.id || "unknown"}` : "anon";
  return `announcement_banner_${mode}_${id}`;
}

async function loadBanner() {
  try {
    const { data } = await api.get("/announcements/banner/");
    announcement.value = data?.id ? data : null;
    dismissedKey.value = "";
    if (announcement.value?.id && localStorage.getItem(storageKey(announcement.value.id))) {
      dismissedKey.value = storageKey(announcement.value.id);
    }
  } catch {
    announcement.value = null;
  }
}

function restoreBanner(key) {
  try {
    localStorage.removeItem(key);
  } catch {
    // Ignore storage failures.
  }
  if (dismissedKey.value === key) {
    dismissedKey.value = "";
  }
}

function dismissBanner() {
  if (!announcement.value?.id) return;
  const key = storageKey(announcement.value.id);
  try {
    localStorage.setItem(key, "1");
  } catch {
    // Ignore storage failures.
  }
  dismissedKey.value = key;
  ui.info("已收起顶部公告横幅", "提示", 3200, {
    action: {
      label: "撤销",
      onClick: () => restoreBanner(key),
    },
  });
}

onMounted(() => {
  loadBanner();
});

watch(
  () => [auth.isAuthenticated, auth.user?.id],
  () => {
    loadBanner();
  }
);
</script>

<style scoped>
.announcement-banner {
  display: flex;
  align-items: stretch;
  justify-content: center;
  gap: 8px;
  padding: 8px 16px;
  border-bottom: 1px solid var(--ui-border);
  background: color-mix(in srgb, var(--ui-primary) 8%, var(--ui-bg));
}

.banner-main {
  display: flex;
  flex: 1 1 auto;
  max-width: 1180px;
  min-width: 0;
  align-items: center;
  justify-content: center;
  gap: 10px;
  border: 0;
  border-radius: 999px;
  padding: 2px 6px;
  background: transparent;
  color: var(--ui-text-highlighted);
  font: inherit;
  cursor: pointer;
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.banner-main:hover strong {
  color: var(--ui-primary);
}

.banner-main svg {flex:none;color:var(--ui-primary-text);}
.banner-main strong {
  overflow:hidden;
  text-overflow:ellipsis;
  font-size:14px;
  color: var(--ui-text-highlighted);
  white-space: nowrap;
  transition: color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.banner-summary {
  font-size:13px;
  min-width: 0;
  overflow: hidden;
  color: var(--ui-text-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.banner-level {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0 9px;
  border-radius: 999px;
  background: var(--ui-bg-accented);
  color: var(--ui-primary);
  font-size: 12px;
  font-weight: 800;
}

.banner-level--emergency {
  background: color-mix(in srgb, var(--ui-error) 16%, var(--ui-bg));
  color: var(--ui-error);
}

.banner-level--important {
  background: var(--ui-bg-muted);
  color: var(--ui-warning);
}

.banner-close {
  flex: 0 0 auto;
  width: 30px;
  height: 30px;
  padding:0;
  border:0;
  border-radius:var(--radius-md);
  background:transparent;
  color: var(--ui-text-muted);
  cursor: pointer;
  font-size: 18px;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.banner-close:hover {
  background: var(--ui-bg-muted);
  color: var(--ui-text-highlighted);
}

.banner-close:active {
  transform: scale(0.93);
}

@media (max-width: 760px) {
  .announcement-banner {
    padding: 8px 10px;
  }

  .banner-main {
    justify-content: flex-start;
  }

  .banner-summary {
    display: none;
  }
}
</style>
