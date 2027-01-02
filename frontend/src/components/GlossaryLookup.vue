<template>
  <section class="glossary-lookup" aria-label="本页术语查询">
    <form role="search" aria-label="查本页术语" @submit.prevent="goTo(matches[0])">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>
      </svg>
      <input ref="input" v-model="query" type="search" autocomplete="off" maxlength="80"
        placeholder="查本页术语，如 VP、封榜" aria-label="查本页术语" @keydown.esc.stop.prevent="clear" />
      <button v-if="query" type="button" aria-label="清空查词内容" @click="clear">清空</button>
      <span v-else>{{ entries.length }} 个术语</span>
    </form>
    <div role="status" class="result-note">
      <template v-if="query.trim()">
        <template v-if="matches.length">
          找到 {{ matches.length }} 个术语{{ matches.length > limit ? "，先显示前 " + limit + " 个" : "" }}
        </template>
        <template v-else>本页没找到，试试其他缩写或中文名。</template>
      </template>
    </div>
    <ul v-if="matches.length">
      <li v-for="entry in matches.slice(0, limit)" :key="entry.index">
        <strong>{{ entry.term }}</strong>
        <div class="term-links">
          <CopyPublicLink v-if="publicId && entry.term.length <= 80" :path="articlePath(publicId, entry.term)" text="复制词条链接"
            :label="'复制词条链接，' + entry.term" />
          <button type="button" :aria-label="'定位原文，' + entry.term" @click="goTo(entry)">定位原文 ↓</button>
        </div>
        <p>{{ entry.description }}</p>
      </li>
    </ul>
  </section>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import CopyPublicLink from "./CopyPublicLink.vue";
import { articlePath } from "../utils/publicLinks";
import { lookupTerms, sharedTerm } from "../utils/glossary";
import { safeScrollIntoView } from "../utils/motion";

const props = defineProps({
  entries: { type: Array, required: true },
  publicId: { type: Number, default: null },
  initialTerm: { type: String, default: "" },
});
const limit = 5;
const input = ref(null);
const query = ref("");
const matches = computed(() => lookupTerms(props.entries, query.value));
watch([() => props.entries, () => props.initialTerm], () => {
  // A shared link can prefill a published term, never arbitrary search history.
  query.value = sharedTerm(props.entries, props.initialTerm);
}, { immediate: true });

function clear() {
  query.value = "";
  input.value?.focus();
}

function goTo(entry) {
  if (!entry?.row.isConnected) return;
  entry.row.focus({ preventScroll: true });
  safeScrollIntoView(entry.row, { block: "center" });
}
</script>

<style scoped>
.glossary-lookup { margin: 14px 0 20px; }
form { display: flex; align-items: center; min-height: 46px; padding: 4px 12px; gap: 10px; border: 1px solid var(--hairline-strong); border-radius: var(--radius-md); background: var(--surface); color: var(--muted); }
form:focus-within { outline: 2px solid var(--accent); outline-offset: 2px; }
input { flex: 1; min-width: 0; width: 100%; font: inherit; font-size: 16px; padding: 4px 0; color: var(--text-strong); background: transparent; border: 0; outline: none; }
input::placeholder { color: var(--muted); font-size: 14px; }
input::-webkit-search-cancel-button { display: none; }
form span, .result-note { color: var(--muted); font-size: 13px; }
form span, form svg { flex: none; }
button { flex: none; min-height: 36px; padding: 0 2px; font: inherit; font-size: 14px; font-weight: 650; color: var(--text-strong); text-decoration: underline; text-underline-offset: 3px; background: transparent; border: 0; cursor: pointer; }
.result-note:not(:empty) { margin-top: 10px; }
ul { margin: 8px 0 0; padding: 0 14px; list-style: none; border-left: 3px solid var(--accent); background: var(--accent-soft); }
li { display: flex; align-items: center; justify-content: space-between; gap: 2px 12px; flex-wrap: wrap; padding: 8px 0 14px; color: var(--text-strong); overflow-wrap: anywhere; }
li + li { border-top: 1px solid var(--hairline-strong); }
strong { font-size: 18px; }
.term-links { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
li p { flex-basis: 100%; margin: 0; font-size: 15px; line-height: 1.75; }
@media (max-width: 360px) {
  form { gap: 6px; padding-inline: 9px; }
  form svg { display: none; }
}
</style>
