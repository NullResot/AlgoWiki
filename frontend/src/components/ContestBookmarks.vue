<template>
  <section class="contest-bookmarks" aria-labelledby="saved-contest-title">
    <header>
      <h2 id="saved-contest-title">{{ auth.isAuthenticated ? "收藏的赛事资料" : "赛事资料" }}</h2>
      <RouterLink v-if="practice" :to="items.length ? target({ progress: 'saved' }) : practice">{{ items.length ? "在历年赛事中查看" : "浏览历年赛事" }}</RouterLink>
    </header>
    <LocalImportPicker v-if="importOptions.length" noun="赛事" unit="场" :options="importOptions"
      :busy="loading || Boolean(saving)" @import="importGuest" @remove="removeLocal" />
    <p v-if="loading" role="status">正在同步个人收藏…</p>
    <div v-else-if="error" role="alert">
      {{ error }}
      <button class="btn" type="button" @click="refresh">重试</button>
    </div>
    <template v-else-if="items.length">
      <ul>
        <li v-for="item in expanded ? items : items.slice(0, 5)" :key="bookmarkKey(item)">
          <RouterLink v-if="practice && item.source_key" :to="target(contestReference(item))">{{ item.year }} {{ item.display_name || item.short_name }}</RouterLink>
          <span v-else>{{ item.year }} {{ item.display_name || item.short_name }}（暂时无法核对）</span>
          <button class="btn btn-mini" type="button" :disabled="Boolean(saving)"
            :aria-label="'取消收藏 ' + item.year + ' ' + (item.display_name || item.short_name)"
            @click="auth.isAuthenticated ? change(item, '') : removeLocal(item)">取消收藏</button>
        </li>
      </ul>
      <button v-if="items.length > 5" class="btn" type="button" :aria-expanded="expanded" @click="expanded = !expanded">
        {{ expanded ? "收起" : "查看全部 " + items.length + " 场" }}
      </button>
      <p>{{ auth.isAuthenticated ? "按收藏时间从近到远排列。" : "保存在本机，使用同一浏览器的人也能看到。" }}</p>
    </template>
    <p v-else-if="practice">在「历年赛事」里点击收藏，就能在这里找到对应资料。</p>
    <p v-else>赛事资料暂未开放。</p>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import LocalImportPicker from "./LocalImportPicker.vue";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";
import { usePracticeProgress } from "../composables/usePracticeProgress";
import { bookmarkKey, contestReference, zoneRoute } from "../utils/training";
import { useAuthStore } from "../stores/auth";

const auth = useAuthStore();
const expanded = ref(false);
const { items, loading, error, refresh, importOptions, importGuest, removeLocal, saving, change } = usePracticeProgress();
const { competitionZoneNav } = useCompetitionZoneNav();
const target = (query = {}) => zoneRoute(competitionZoneNav.value, "practice", query);
const practice = computed(() => target());
</script>

<style scoped>
.contest-bookmarks { display: grid; gap: 12px; overflow-wrap: anywhere; min-width: 0; }
.contest-bookmarks h2 { font-size: 1.125rem; margin: 0; scroll-margin-top: 90px; }
.contest-bookmarks li a, .contest-bookmarks li span { flex: 1 1 140px; min-width: 0; }
.contest-bookmarks li a { font-weight: 600; padding-block: 7px; }
.contest-bookmarks header, .contest-bookmarks li { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.contest-bookmarks header, .contest-bookmarks li { justify-content: space-between; }
.contest-bookmarks p, .contest-bookmarks li span { color: var(--muted); font-size: 14px; margin: 0; }
.contest-bookmarks a { color: var(--link); font-size: 15px; overflow-wrap: anywhere; }
.contest-bookmarks a:hover { text-decoration: underline; }
.contest-bookmarks ul { list-style: none; padding: 0; margin: 0; }
.contest-bookmarks li { padding: 10px 0; border-bottom: 1px solid var(--hairline); }
</style>
