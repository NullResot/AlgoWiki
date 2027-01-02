<template>
  <div v-if="visible || (checkingCandidate && reserve)" class="announcement-slot">
    <div v-if="visible && announcement" class="announcement-banner" role="region" aria-label="站内公告">
      <button class="banner-main" type="button" @click="openAnnouncement">
        <span class="banner-level" :class="`banner-level--${announcement.level || 'normal'}`">
          {{ levelLabel }}
        </span>
        <strong>{{ announcement.title }}</strong>
        <span v-if="announcement.summary" class="banner-summary">{{ announcement.summary }}</span>
      </button>
      <button v-if="showCandidate && announcement.requires_ack" class="banner-ack" type="button" @click="acknowledge">我已知晓</button>
      <button v-else class="banner-close" type="button" aria-label="关闭公告横幅" @click="dismissBanner">×</button>
    </div>
    <div v-else class="banner-pending" aria-hidden="true"></div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";

import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";

const auth = useAuthStore();
const router = useRouter();
const ui = useUiStore();
const props = defineProps({
  candidate: { type: Object, default: null },
  banner: { type: Object, default: null },
  checkingCandidate: Boolean,
});
const emit = defineEmits(["open", "acknowledge"]);
const reserve = ref(true);
const showCandidate = computed(() => Boolean(props.candidate) && (
  !props.banner || props.banner.id === props.candidate.id ||
  !["important", "emergency"].includes(props.banner.level)
));
const announcement = computed(() => showCandidate.value ? props.candidate : props.banner);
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

watch(() => storageKey("layout"), key => {
  // A single account-scoped layout bit, never a cached notice or acknowledgement.
  try {
    reserve.value = localStorage.getItem(key) !== "0";
  } catch {
    reserve.value = true;
  }
}, { immediate: true });

watch(() => [auth.user?.id, announcement.value?.id], () => {
  const key = storageKey(announcement.value?.id);
  try {
    dismissedKey.value = localStorage.getItem(key) ? key : "";
  } catch {
    dismissedKey.value = "";
  }
}, { immediate: true });

function acknowledge() {
  dismissBanner(false);
  emit("acknowledge");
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

function dismissBanner(allowUndo = true) {
  if (!announcement.value?.id) return;
  const key = storageKey(announcement.value.id);
  try {
    localStorage.setItem(key, "1");
  } catch {
    // Ignore storage failures.
  }
  dismissedKey.value = key;
  if (allowUndo) ui.info("已收起顶部公告横幅", "提示", 3200, {
    action: {
      label: "撤销",
      onClick: () => restoreBanner(key),
    },
  });
}

defineExpose({ dismissBanner });

async function openAnnouncement() {
  if (!announcement.value?.id) return;
  if (showCandidate.value) return emit("open");
  await router.push({
    name: "announcements",
    query: { announcement: String(announcement.value.id) },
  });
}

watch([visible, () => props.checkingCandidate], ([shown, waiting]) => {
  if (waiting) return;
  reserve.value = shown;
  try {
    localStorage.setItem(storageKey("layout"), shown ? "1" : "0");
  } catch {
    // The actual announcement always follows the current API response.
  }
}, { flush: "post" });
</script>

<style scoped>
.announcement-slot { min-height: 47px; }
.banner-pending { min-height: 47px; background: var(--surface-page); }
.announcement-banner {
  min-height: 47px;
  display: flex;
  align-items: stretch;
  justify-content: center;
  gap: 8px;
  padding: 8px 16px;
  border-bottom: 1px solid var(--hairline);
  background: color-mix(in srgb, var(--accent) 8%, var(--surface-strong));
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
  color: var(--text);
  font: inherit;
  cursor: pointer;
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.banner-main:hover strong {
  color: var(--accent);
}

.banner-main strong {
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--text-strong);
  white-space: nowrap;
  transition: color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.banner-summary {
  min-width: 0;
  overflow: hidden;
  color: var(--muted);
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
  background: var(--pill-bg);
  color: var(--pill-text);
  font-size: 12px;
  font-weight: 800;
}

.banner-level--emergency {
  background: var(--surface-emergency);
  color: var(--surface-emergency-text);
}

.banner-level--important {
  background: var(--surface-warning);
  color: var(--surface-warning-text);
}

.banner-ack {
  border: 0;
  background: transparent;
  color: var(--accent);
  font-weight: 700;
  cursor: pointer;
  flex: none;
}

.banner-close {
  flex: 0 0 auto;
  width: 30px;
  height: 30px;
  border: 1px solid var(--hairline);
  border-radius: 999px;
  background: var(--surface-strong);
  color: var(--text-soft);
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
  background: var(--surface-soft);
  color: var(--text-strong);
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
