<script setup>
import { useOutlineScroll } from "../composables/useOutlineScroll";
import { ref } from "vue";
import { ChevronRight, FileText, Folder, FolderOpen, ListTree } from "@lucide/vue";

defineProps({
  title: { type: String, default: "当前章节目录" },
  items: { type: Array, required: true },
  activeId: [Number, String],
  loading: Boolean,
});
defineEmits(["select", "toggle"]);
const open = defineModel("open", { type: Boolean, default: false });
const list = ref(null);
const { follow, manual } = useOutlineScroll();
function reveal(anchorId) {
  const box = list.value;
  if (!box || !box.clientHeight) return;
  const row = Array.from(box.children).find(el => el.dataset.anchorId === anchorId);
  if (row) follow(box, row.offsetTop, row.offsetHeight);
}
defineExpose({ reveal });
</script>

<template>
  <nav :aria-label="title" class="chapters">
    <div class="heading">
      <ListTree :size="18" />
      {{ title }}
      <UBadge variant="soft" color="neutral" size="sm">{{ items.length }}</UBadge>
      <button class="mobile" aria-controls="chapter-list" :aria-expanded="open"
        :aria-label="title" type="button" @click="open = !open">
        <ChevronRight :size="16" />
      </button>
    </div>
    <div id="chapter-list" ref="list" class="entries" :class="{ open }"
      @wheel.passive="manual" @touchmove.passive="manual" @pointerdown="manual" @keydown="manual">
      <div v-for="node in items" :key="node.id" :data-anchor-id="node.anchorId"
        class="entry" :class="{ current: node.id === activeId, nested: node.depth > 0 }"
        :style="{ marginInlineStart: Math.min(node.depth, 6) * 14 + 'px' }">
        <button type="button" class="jump" :aria-current="node.id === activeId ? 'location' : undefined"
          @click="$emit('select', node)">
          <component v-if="!node.depth" :is="node.icon || (node.hasChildren ? (node.isExpanded ? FolderOpen : Folder) : FileText)"
            :size="17" :stroke-width="1.7" />
          <span>{{ node.text }}</span>
        </button>
        <button v-if="node.hasChildren" class="expand" type="button" :aria-expanded="node.isExpanded"
          :aria-label="(node.isExpanded ? '收起' : '展开') + node.text" @click="$emit('toggle', node.id)">
          <ChevronRight :size="15" />
        </button>
      </div>
      <p v-if="!items.length && !loading" class="meta">当前章节暂无子目录。</p>
    </div>
  </nav>
</template>

<style scoped>
.heading, .entry, button { display:flex; align-items:center; }
.heading {
  position:relative;
  padding:6px 10px;
  gap:9px;
  color:var(--ui-text-highlighted);
  font-size:14px;
  font-weight:600;
}
.heading > svg {color:var(--ui-primary-text);}
.heading > span {margin-left:auto;}
.entries {
  position:relative;
  margin-top:12px;
  padding:0 3px 4px 0;
  max-height:calc(100dvh - 160px);
  overflow:auto;
  scrollbar-width:thin;
  scrollbar-color:var(--ui-border-accented) transparent;
  overscroll-behavior:contain;
}
.entry {
  margin-top:3px;
  border-radius:var(--radius-lg);
  color:var(--ui-text-toned);
}
button {
  border:0;
  background:transparent;
  font:inherit;
  color:inherit;
  cursor:pointer;
  border-radius:inherit;
}
button:focus-visible {outline-offset:-2px;}
.jump {
  flex:1;
  gap:10px;
  padding:9px 10px;
  font-size:14px;
  font-weight:500;
  line-height:1.55;
  text-align:left;
  overflow-wrap:anywhere;
  min-width:0;
}
.jump svg {flex:none;color:var(--ui-text-muted);}
.expand {
  justify-content:center;
  width:30px;
  height:30px;
  margin-right:4px;
  color:var(--ui-text-muted);
  flex:none;
}
.nested {position:relative;margin-top:0;color:var(--ui-text-muted);}
.nested::before {
  content:"";
  position:absolute;
  inset:0 auto 0 4px;
  width:1px;
  background:var(--ui-border);
}
.nested .jump {padding:7px 8px 7px 20px;font-weight:400;font-size:13px;}
.entry:hover {background:var(--ui-bg-muted);color:var(--ui-text-highlighted);}
.expand:hover {background:var(--ui-bg-elevated);color:var(--ui-text-highlighted);}
.entry.current {background:var(--ui-color-primary-50);color:var(--ui-primary-text);}
.current .jump {font-weight:600;}
.current svg {color:var(--ui-primary-text);}
.current::before {background:var(--ui-primary);width:2px;}
[aria-expanded="true"] svg {transform:rotate(90deg);}
@media (prefers-reduced-motion:no-preference) {
  [aria-expanded] svg {transition:transform .16s ease;}
  .entry {transition:background-color .16s ease;}
}
.mobile {display:none;}
@media (max-width:1200px) {
  .mobile {display:flex;position:absolute;inset:0;justify-content:flex-end;padding-right:12px;}
  .heading {background:var(--ui-bg-muted);border-radius:var(--radius-lg);padding:12px 42px 12px 12px;}
  .entries:not(.open) {display:none;}
  .entries {max-height:55dvh;}
  .expand {width:40px;height:40px;}
  .jump {min-height:44px;}
}
</style>
