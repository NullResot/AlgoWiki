import { computed, provide, ref, watch } from "vue";
import { useRoute } from "vue-router";

import api from "../services/api";
import { readAnnouncements, readerMode } from "../services/announcementReader";

export const retryNoticesKey = Symbol("retryNotices");

export function useAnnouncementPopup(auth) {
  const route = useRoute();
  const showAnnouncement = ref(false);
  const checkingAnnouncement = ref(false);
  const activeAnnouncement = ref(null);
  const banner = ref(null);
  let loadedForAuthState = "";
  const inlineAnnouncement = computed(() =>
    ["important", "emergency"].includes(activeAnnouncement.value?.level)
      ? null : activeAnnouncement.value
  );
  let generation = 0;

  async function tryOpenAnnouncement() {
    if (!route.name || route.name === "auth" || route.name === "pulse") return;
    const mode = readerMode(auth);
    if (loadedForAuthState === mode) return;
    loadedForAuthState = mode;

    const requestGeneration = ++generation;
    checkingAnnouncement.value = true;
    let data;
    try {
      data = await readAnnouncements(auth, route.name === "home");
    } catch {
      if (requestGeneration === generation) loadedForAuthState = "";
      return;
    } finally {
      if (requestGeneration === generation) checkingAnnouncement.value = false;
    }
    if (requestGeneration !== generation || mode !== readerMode(auth)) return;
    banner.value = data?.banner?.id ? data.banner : null;
    const candidate = data?.candidate;
    if (!candidate?.id) return;

    if (!auth?.isAuthenticated) {
      const key = `anon_seen_announcement_${candidate.id}`;
      try {
        if (localStorage.getItem(key)) return;
      } catch {
        // Ignore storage read restrictions.
      }
    }

    activeAnnouncement.value = candidate;
    showAnnouncement.value = !inlineAnnouncement.value;
  }

  async function dismissAnnouncement() {
    const current = activeAnnouncement.value;
    showAnnouncement.value = false;
    if (!current) return;
    activeAnnouncement.value = null;

    if (auth?.isAuthenticated) {
      try {
        await api.post(`/announcements/${current.id}/acknowledge/`);
      } catch {
        // Keep UX non-blocking for popup close.
      }
    } else {
      try {
        localStorage.setItem(`anon_seen_announcement_${current.id}`, "1");
      } catch {
        // Ignore storage write errors.
      }
    }
  }

  // If the shared request failed, retrying the feed should also restore an
  // important popup. A successful popup is never re-opened by this retry.
  provide(retryNoticesKey, tryOpenAnnouncement);

  watch(
    () => [readerMode(auth), route.name],
    ([mode, name], previous) => {
      if (mode !== previous?.[0] || name === "auth" || name === "pulse") {
        generation++;
        checkingAnnouncement.value = false;
        banner.value = null;
        activeAnnouncement.value = null;
        showAnnouncement.value = false;
        loadedForAuthState = "";
      }
      tryOpenAnnouncement();
    },
    { immediate: true }
  );

  return {
    inlineAnnouncement,
    banner,
    checkingAnnouncement,
    showAnnouncement,
    activeAnnouncement,
    dismissAnnouncement,
  };
}
