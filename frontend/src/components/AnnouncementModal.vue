<template>
  <Teleport to="body">
    <Transition name="aw-modal">
      <div v-if="visible && announcement" class="modal-wrap" @click.self="emit('close')">
        <article ref="panel" class="modal aw-modal-panel" role="dialog" aria-modal="true"
          :aria-label="announcement.title || '站内公告'" :data-level="announcement.level">
          <header>
            <span class="symbol"><component :is="announcement.level === 'emergency' ? TriangleAlert : Megaphone" :size="19" /></span>
            <strong>{{ levelLabel }}</strong>
            <time v-if="announcement.created_at" :datetime="announcement.created_at">{{ formatDate(announcement.created_at) }}</time>
            <UButton variant="ghost" color="neutral" aria-label="关闭公告" @click="emit('close')"><X :size="17" /></UButton>
          </header>
          <div class="reading">
            <h3>{{ announcement.title }}</h3>
            <p v-if="announcement.summary && announcement.summary.trim() !== announcement.content_md?.trim()" class="summary">{{ announcement.summary }}</p>
            <section ref="markdownRef" class="markdown" v-html="htmlContent"></section>
          </div>
          <footer>
            <RouterLink v-if="!needsAck" to="/announcements" @click="emit('close')">
              全部公告 <ChevronRight :size="14" />
            </RouterLink>
            <UButton class="confirm" @click="emit('close', true)">{{ needsAck ? "我已知晓" : "知道了" }}</UButton>
          </footer>
        </article>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ChevronRight, Megaphone, TriangleAlert, X } from "@lucide/vue";
import { formatDate } from "../utils/format";
import { computed, ref } from "vue";

import { useMarkdownCodeCopy } from "../composables/useMarkdownCodeCopy";
import { useOverlayA11y } from "../composables/useOverlayA11y";
import { renderMarkdown } from "../services/markdown";

const props = defineProps({
  preview: Boolean,
  visible: {
    type: Boolean,
    default: false,
  },
  announcement: {
    type: Object,
    default: null,
  },
});

const emit = defineEmits(["close"]);
const markdownRef = ref(null);

const isOpen = computed(() => Boolean(props.visible && props.announcement));
const htmlContent = computed(() => renderMarkdown(props.announcement?.content_md || ""));
const panel = ref(null);
const needsAck = computed(() => props.announcement?.requires_ack && !props.preview);
const levelLabel = computed(() => {
  const labels = {
    emergency: "紧急公告",
    important: "重要公告",
    normal: "站内公告",
    low: "站内公告",
  };
  return labels[props.announcement?.level] || "站内公告";
});

useOverlayA11y(isOpen, () => emit("close"), { containerRef: panel });
useMarkdownCodeCopy(markdownRef, () => [props.visible, htmlContent.value]);
</script>

<style scoped>
.modal-wrap {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal, 1200);
  display: grid;
  place-items: center;
  box-sizing: border-box;
  padding: 20px;
  overflow: hidden;
  background: color-mix(in srgb, #020617 44%, transparent);
}

.modal {
  --accent:var(--ui-primary-text);
  --wash:var(--ui-color-primary-50);
  display:flex;
  flex-direction:column;
  width:min(520px,100%);
  min-width:0;
  max-height:calc(100dvh - 40px);
  box-sizing:border-box;
  overflow:hidden;
  overflow-wrap:anywhere;
  border-radius:var(--radius-2xl);
  background:var(--ui-bg);
  box-shadow:0 20px 70px rgb(15 23 42 / .22);
}
[data-level="emergency"] {--accent:#b91c1c;--wash:#fef2f2;}
[data-level="important"] {--accent:#92400e;--wash:#fffbeb;}
header,footer,footer a {display:flex;align-items:center;gap:10px;}
header,footer {flex:none;padding:16px 24px;font-size:14px;}
header {color:var(--accent);padding-bottom:0;}
header button,.confirm {margin-left:auto;}
.symbol {display:grid;place-items:center;background:var(--wash);width:34px;height:34px;border-radius:10px;}
time {font-size:12px;color:var(--ui-text-muted);}
.reading {overflow-y:auto;overscroll-behavior:contain;padding:18px 24px 24px;}
h3 {font-size:clamp(22px,3vw,25px);line-height:1.4;}
.summary {color:var(--ui-text-muted);margin:10px 0;}
.modal .markdown {font-size:15px;line-height:1.8;color:var(--ui-text-toned);}
.markdown :deep(> :first-child) {margin-top:12px;}
.markdown :deep(> :last-child) {margin-bottom:0;}
footer {border-top:1px solid var(--ui-border);padding-block:13px;background:var(--ui-bg-muted);}
footer a {gap:3px;color:var(--ui-text-muted);font-size:13px;}
footer a:hover {color:var(--ui-primary-text);}
.confirm {background:var(--ui-primary-text);padding:8px 19px;border-radius:var(--radius-lg);}
.confirm:hover {background:var(--ui-color-primary-800);}
@media(max-width:600px){
  .modal-wrap {padding:10px;}
  .modal {max-height:calc(100dvh - 20px);}
  header,.reading,footer {padding-inline:18px;}
}
</style>
