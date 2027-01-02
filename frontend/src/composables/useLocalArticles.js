import { onBeforeUnmount, onMounted, shallowRef } from "vue";
import { articleBookmarksKey, localArticles } from "../utils/articleBookmarks";

const localChange = "algowiki:article-bookmarks";

export function useLocalArticles() {
  const entries = shallowRef([]);
  const failed = shallowRef(false);
  function refresh() {
    try {
      entries.value = localArticles();
      failed.value = false;
    } catch {
      entries.value = [];
      failed.value = true;
    }
  }
  function onStorage(event) {
    if (!event.key || event.key === articleBookmarksKey) refresh();
  }
  onMounted(() => {
    refresh();
    window.addEventListener("storage", onStorage);
    window.addEventListener(localChange, refresh);
  });
  onBeforeUnmount(() => {
    window.removeEventListener("storage", onStorage);
    window.removeEventListener(localChange, refresh);
  });
  return { entries, failed, refresh };
}

export function notifyLocalArticleChange() {
  window.dispatchEvent(new Event(localChange));
}
