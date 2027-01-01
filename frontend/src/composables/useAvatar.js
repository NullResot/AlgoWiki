import { computed, ref, watch } from "vue";
import { sanitizeHref } from "../utils/url.js";

export const defaultAvatar = "/wiki-assets/default-avatar.svg";

export function useAvatar(getUrl) {
  const source = computed(() => sanitizeHref(getUrl()) || defaultAvatar);
  const unavailable = ref(false);
  const url = computed(() => unavailable.value ? defaultAvatar : source.value);
  // The same card can show a different user after a list refresh.
  watch(source, () => { unavailable.value = false; });
  function onError() {
    if (url.value !== defaultAvatar) unavailable.value = true;
  }
  return { url, onError };
}
