<template>
  <button v-if="path" ref="trigger" type="button" class="copy-public-link" :aria-label="label"
    :title="label" @click="copy">
    <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none"
      stroke="currentColor" stroke-width="1.9" stroke-linecap="round">
      <path d="M9 15l6-6m-3 8-1.4 1.4a5 5 0 0 1-7-7L7 8m5-1 1.4-1.4a5 5 0 0 1 7 7L17 16" />
    </svg>
    {{ text }}
  </button>
  <Teleport v-if="manual" to="body">
    <dialog ref="dialog" class="copy-dialog" aria-label="手动复制链接" @keydown.esc.stop @keydown.tab.stop @close="manual = ''">
      <h2>手动复制链接</h2>
      <p>浏览器未允许自动复制。长按或选中下面的链接即可复制。</p>
      <textarea ref="address" :value="manual" readonly rows="3" aria-label="公开链接" @click="$event.target.select()"></textarea>
      <button type="button" class="btn btn-accent" @click="dialog.close()">关闭</button>
    </dialog>
  </Teleport>
</template>

<script setup>
import { nextTick, ref } from "vue";
import { useUiStore } from "../stores/ui";
import { absolutePublicLink } from "../utils/publicLinks";

const props = defineProps({
  path: { type: String, required: true },
  label: { type: String, required: true },
  text: { type: String, default: "复制链接" },
});
const ui = useUiStore();
const manual = ref("");
const trigger = ref(null);
const dialog = ref(null);
const address = ref(null);

async function copy() {
  const value = absolutePublicLink(props.path, window.location.origin);
  if (!value) return;
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(value);
      ui.success("链接已复制");
      return;
    } catch {
      // Some in-app browsers expose the API but block clipboard access.
    }
  }
  if (!trigger.value?.isConnected) return;
  manual.value = value;
  await nextTick();
  dialog.value?.showModal();
  address.value?.focus();
  address.value?.select();
}
</script>

<style scoped>
.copy-public-link {
  display: inline-flex; align-items: center; justify-content: center; gap: 5px;
  background: transparent; border: none; padding: 0 2px; min-height: 38px; flex: none;
  color: var(--link); cursor: pointer; font-size: 14px; font-weight: 600; white-space: nowrap;
}
.copy-public-link:hover { text-decoration: underline; text-underline-offset: 4px; }
.copy-dialog {
  width: min(420px, 92vw); padding: 22px; border: 1px solid var(--hairline);
  background: var(--surface); color: var(--text-strong); border-radius: var(--radius-md); box-shadow: var(--shadow-md);
}
.copy-dialog::backdrop { background: rgb(6 19 28 / 55%); }
.copy-dialog h2 { margin: 0; font-size: 20px; }
.copy-dialog p { color: var(--text-soft); font-size: 15px; line-height: 1.6; }
.copy-dialog textarea {
  width: 100%; resize: vertical; padding: 10px; font: inherit; font-size: 16px; margin: 0 0 14px;
  border: 1px solid var(--hairline-strong); border-radius: 8px;
  color: var(--text-strong); background: var(--surface-soft); overflow-wrap: anywhere;
}
</style>
