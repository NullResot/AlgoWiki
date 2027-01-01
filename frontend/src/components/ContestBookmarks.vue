<template>
  <section class="contest-bookmarks">
    <header>
      <h3>收藏的赛事资料</h3>
      <RouterLink v-if="practice" :to="items.length ? target({ progress: 'saved' }) : practice">{{ items.length ? "查看全部收藏" : "浏览历年赛事" }}</RouterLink>
    </header>
    <button v-if="guestCount" type="button" class="btn" :disabled="loading || Boolean(saving)" @click="importGuest">
      从本机导入游客收藏（{{ guestCount }} 场）
    </button>
    <RouterLink v-if="guestCount && practice" :to="practice">到历年赛事核对或移除本机记录</RouterLink>
    <p v-if="loading" role="status">正在同步个人收藏…</p>
    <div v-else-if="error" role="alert">
      {{ error }}
      <button class="btn" type="button" @click="refresh">重试</button>
    </div>
    <template v-else-if="items.length && practice">
      <ul>
        <li v-for="item in items.slice(0, 5)" :key="item.id">
          <RouterLink :to="target(contestReference(item))">{{ item.year }} {{ item.display_name || item.short_name }}</RouterLink>
          <button class="btn btn-mini" type="button" :disabled="Boolean(saving)" @click="change(item, '')">取消收藏</button>
        </li>
      </ul>
      <p>按最近收藏的顺序显示，只有你能看到。</p>
    </template>
    <p v-else-if="practice">在「历年赛事」里点击收藏，就能在这里找到对应资料。</p>
    <p v-else>赛事资料暂未开放。</p>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";
import { useCompetitionZoneNav } from "../composables/useCompetitionZoneNav";
import { usePracticeProgress } from "../composables/usePracticeProgress";
import { contestReference, zoneRoute } from "../utils/training";

const { items, loading, error, refresh, guestCount, importGuest, saving, change } = usePracticeProgress();
const { competitionZoneNav } = useCompetitionZoneNav();
const target = (query = {}) => zoneRoute(competitionZoneNav.value, "practice", query);
const practice = computed(() => target());
</script>

<style scoped>
.contest-bookmarks { display: grid; gap: 14px; }
.contest-bookmarks header, .contest-bookmarks li { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.contest-bookmarks header, .contest-bookmarks li { justify-content: space-between; }
.contest-bookmarks p, .contest-bookmarks li span { color: var(--muted); font-size: 14px; margin: 0; }
.contest-bookmarks a { color: var(--link); font-size: 15px; overflow-wrap: anywhere; }
.contest-bookmarks a:hover { text-decoration: underline; }
.contest-bookmarks ul { list-style: none; padding: 0; margin: 0; }
.contest-bookmarks li { padding: 10px 0; border-bottom: 1px solid var(--hairline); }
</style>
