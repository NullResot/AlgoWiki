import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";

import api from "../services/api";

export function useAnnouncementPopup(auth) {
  const route = useRoute();
  const showAnnouncement = ref(false);
  const activeAnnouncement = ref(null);
  const loadedForAuthState = ref("");
  const inlineAnnouncement = computed(() =>
    ["important", "emergency"].includes(activeAnnouncement.value?.level)
      ? null : activeAnnouncement.value
  );
  let generation = 0;

  function currentModeKey() {
    return auth?.isAuthenticated ? `auth:${auth.user?.id || "unknown"}` : "anon";
  }

  async function fetchCandidateAnnouncement() {
    try {
      const { data } = await api.get("/announcements/popup-candidate/");
      return data?.id ? data : null;
    } catch {
      return null;
    }
  }

  async function tryOpenAnnouncement() {
    if (!route.name || route.name === "auth" || route.name === "pulse") return;
    const mode = currentModeKey();
    if (loadedForAuthState.value === mode) return;
    loadedForAuthState.value = mode;

    const requestGeneration = ++generation;
    const candidate = await fetchCandidateAnnouncement();
    if (!candidate || requestGeneration !== generation || mode !== currentModeKey()) return;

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

  watch(
    () => [currentModeKey(), route.name],
    ([mode, name], previous) => {
      if (mode !== previous?.[0] || name === "auth" || name === "pulse") {
        generation++;
        activeAnnouncement.value = null;
        showAnnouncement.value = false;
        loadedForAuthState.value = "";
      }
      tryOpenAnnouncement();
    },
    { immediate: true }
  );

  return {
    inlineAnnouncement,
    showAnnouncement,
    activeAnnouncement,
    dismissAnnouncement,
  };
}
