import { ref, watch } from "vue";
import { readerFor } from "../services/markdownReader.js";

export function useMarkdownPreview(source, debounceMs = 0) {
  const html = ref("");
  watch(source, (text, previous, onCleanup) => {
    if (!text) {
      html.value = "";
      return;
    }
    if (!debounceMs) html.value = "";
    let active = true;
    const update = async () => {
      const renderer = await readerFor(text);
      if (active) html.value = renderer.renderMarkdown(text);
    };
    const timer = previous && debounceMs ? setTimeout(update, debounceMs) : null;
    if (!timer) void update();
    onCleanup(() => {
      active = false;
      if (timer) clearTimeout(timer);
    });
  }, { immediate: true });
  return html;
}
