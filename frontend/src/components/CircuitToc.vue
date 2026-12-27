<template>
  <nav class="outline-nav" aria-label="本页目录">
    <UButton variant="ghost" color="neutral" class="outline-head" type="button" :aria-expanded="open" @click="open = !open">
      本页目录
      <component :size="16" :is="open ? IconChevronUp : IconChevronDown" />
    </UButton>
    <div v-show="open" ref="scrollBox" class="outline-scroll" @scroll.passive="updateFades"
      @wheel.passive="manual" @touchmove.passive="manual" @pointerdown="manual" @keydown="manual"
      :class="{ 'fade-top': fadeTop, 'fade-bottom': fadeBottom }">
      <svg aria-hidden="true" width="60" :height="items.length * row">
        <defs>
          <clipPath :id="clip">
            <rect width="60" :height="row" :style="{ transform: 'translateY(' + active * row + 'px)' }" />
          </clipPath>
        </defs>
        <path :d="line" stroke="var(--ui-border-accented)" />
        <path :d="line" stroke="var(--ui-primary)" stroke-width="2" :clip-path="'url(#' + clip + ')'" />
      </svg>
      <div v-for="(item, i) in items" :key="item.id" class="entry"
        :style="{ height: row + 'px', paddingLeft: x(i) + 16 + 'px' }">
        <a :href="'#' + item.id" :title="item.text" :aria-current="i === active ? 'location' : undefined"
          @click.prevent="jump(item.id)">{{ item.text }}</a>
        <UButton variant="ghost" color="neutral" v-if="item.hasChildren" type="button" :aria-expanded="item.isExpanded"
          :aria-label="(item.isExpanded ? '收起' : '展开') + item.text" @click="emit('toggle', item.id)">
          <component :size="16" :is="item.isExpanded ? IconChevronDown : IconChevronRight" />
        </UButton>
      </div>
    </div>
  </nav>
</template>

<script setup>
import { ChevronDown as IconChevronDown, ChevronRight as IconChevronRight, ChevronUp as IconChevronUp } from "@lucide/vue";
import { useOutlineScroll } from "../composables/useOutlineScroll";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from "vue";

const props = defineProps({ items: { type: Array, required: true } });
const emit = defineEmits(["jump", "toggle"]);
const row = 32;
const { follow, manual, stop } = useOutlineScroll();
const clip = "toc-" + useId();
const active = ref(0);
const compact = window.matchMedia("(max-width: 960px)");
const open = ref(!compact.matches);
function resetLayout() {
  open.value = !compact.matches;
}
const scrollBox = ref(null);
const fadeTop = ref(false);
const fadeBottom = ref(false);
function updateFades() {
  const box = scrollBox.value;
  if (!box || !open.value) return;
  fadeTop.value = box.scrollTop > 1;
  fadeBottom.value = box.scrollHeight - box.clientHeight - box.scrollTop > 1;
}
async function jump(id) {
  if (compact.matches) {
    open.value = false;
    // Measure the target after removing the expanded outline from the flow.
    await nextTick();
  }
  emit("jump", id);
}
const x = i => 3.5 + props.items[i].depth * 11;
const line = computed(() => {
  let path = "M3.5 0";
  for (let i = 1; i < props.items.length; i++) {
    if (x(i) !== x(i - 1)) path += ` V${i * row - 6} L${x(i)} ${i * row + 6}`;
  }
  return path + " V" + props.items.length * row;
});

let headings = [];
let frame;
function sync() {
  frame = 0;
  // Headings are in document order. Only read the layout of the search path.
  let low = 0;
  let high = headings.length;
  while (low < high) {
    const mid = (low + high) >> 1;
    if (headings[mid].node.getBoundingClientRect().top <= 115) low = mid + 1;
    else high = mid;
  }
  let index = headings[Math.max(0, low - 1)]?.index ?? 0;
  if (window.scrollY > 0 && window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2) {
    index = headings[headings.length - 1]?.index ?? 0;
  }
  active.value = index;
}
function schedule() {
  if (!frame) frame = requestAnimationFrame(sync);
}
function refresh() {
  headings = props.items.map((item, index) => ({
    index, node: document.getElementById(item.id),
  })).filter(item => item.node);
  updateFades();
  schedule();
}
watch(() => props.items, refresh, { flush: "post" });
function revealActive(immediate = false) {
  if (!open.value) return stop();
  follow(scrollBox.value, active.value * row, row, immediate);
  updateFades();
}
watch(active, () => revealActive(), { flush: "post" });
watch(open, () => revealActive(true), { flush: "post" });
function onResize() {
  revealActive(true);
  schedule();
}
onMounted(() => {
  refresh();
  compact.addListener(resetLayout);
  window.addEventListener("scroll", schedule, { passive: true });
  window.addEventListener("resize", onResize);
});
onBeforeUnmount(() => {
  compact.removeListener(resetLayout);
  cancelAnimationFrame(frame);
  window.removeEventListener("scroll", schedule);
  window.removeEventListener("resize", onResize);
});
</script>

<style scoped>
.outline-nav { min-width: 0; align-self: start; position: sticky; top: 100px; font-size: 14px; }
button :deep(svg) { width: 14px; height: 14px; }
button { background: none; font:inherit; border: none; padding: 0; cursor: pointer; color: inherit; display: flex; align-items: center; }
.outline-head { width: 100%; justify-content: space-between; font-weight: 600; color: var(--ui-text-highlighted); padding: 6px 0 10px; }
.outline-scroll { position: relative; max-height: calc(100dvh - 160px);
  overflow: hidden auto;
  scrollbar-width: thin;
  scrollbar-color: var(--ui-border) transparent;
  scrollbar-gutter: stable;
  overscroll-behavior: contain;
  overflow-anchor: none;
  padding-right: 6px;
  --fade-start: 0px;
  --fade-end: 0px;
  mask-image: linear-gradient(transparent, black var(--fade-start), black calc(100% - var(--fade-end)), transparent);
}
.outline-scroll:is(:hover,:focus-within) {scrollbar-color:var(--ui-border-accented) transparent;}
.fade-top { --fade-start: 14px; }
.fade-bottom { --fade-end: 14px; }
.entry :focus-visible { outline-offset: -2px; }
.outline-scroll > svg { position: absolute; top: 0; left: 0; fill: none; pointer-events: none; }
.entry { display: flex; align-items: center; color: var(--ui-text-muted); }
.entry button { padding: 7px; margin-left: auto; }
a { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; line-height: 2; flex: 1; }
a[aria-current], a:hover, button:hover { color: var(--ui-primary); }
a[aria-current] { font-weight: 600; color: var(--ui-color-primary-700); }
.entry a { transition: color .15s; }
@media (prefers-reduced-motion: no-preference) { rect { transition: transform .12s ease-out; } }
@media (max-width: 960px) {
  .outline-nav { position: static; border-bottom: 1px solid var(--ui-border); }
  .outline-scroll { max-height: 40vh; margin-bottom: 10px; }
}
</style>
