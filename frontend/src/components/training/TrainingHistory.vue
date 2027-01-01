<template>
  <section class="training-history">
    <header>
      <h3>我的补题进度</h3>
      <RouterLink v-if="practice" :to="practice">浏览所有场次</RouterLink>
    </header>
    <button v-if="guestCount" type="button" class="btn" :disabled="loading || Boolean(saving)" @click="importGuest">
      从本机导入游客进度（{{ guestCount }} 场）
    </button>
    <RouterLink v-if="guestCount && practice" :to="practice">到历年补题核对或移除本机记录</RouterLink>
    <p v-if="loading" role="status">正在同步个人进度…</p>
    <div v-else-if="error" role="alert">
      {{ error }}
      <button class="btn" type="button" @click="refresh">重试</button>
    </div>
    <template v-else-if="items.length && practice">
      <div class="totals">
        <RouterLink v-for="(label, key) in progressLabels" :key="key" :to="target({ progress: key })">
          {{ label }} <strong>{{ items.filter((item) => item.status === key).length }}</strong>
        </RouterLink>
      </div>
      <ul>
        <li v-for="item in items.slice(0, 5)" :key="item.id">
          <RouterLink :to="target({ practice: item.id })">{{ item.year }} {{ item.display_name || item.short_name }}</RouterLink>
          <span>{{ progressLabels[item.status] }}</span>
        </li>
      </ul>
      <p>最近修改的场次。进度由自己标记，只有你能看到。</p>
    </template>
    <p v-else-if="practice">在历年补题中点「加入待补」，就可以在这里或首页接着练。</p>
    <p v-else>补题专区暂未开放。</p>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";
import { useCompetitionZoneNav } from "../../composables/useCompetitionZoneNav";
import { usePracticeProgress } from "../../composables/usePracticeProgress";
import { progressLabels, zoneRoute } from "../../utils/training";

const { items, loading, error, refresh, guestCount, importGuest, saving } = usePracticeProgress();
const { competitionZoneNav } = useCompetitionZoneNav();
const target = (query = {}) => zoneRoute(competitionZoneNav.value, "practice", query);
const practice = computed(() => target());
</script>

<style scoped>
.training-history { display: grid; gap: 14px; }
.training-history header, .training-history li, .totals { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.training-history header, .training-history li { justify-content: space-between; }
.training-history p, .training-history li span { color: var(--muted); font-size: 14px; margin: 0; }
.training-history a { color: var(--link); font-size: 15px; overflow-wrap: anywhere; }
.training-history a:hover { text-decoration: underline; }
.training-history ul { list-style: none; padding: 0; margin: 0; }
.training-history li { padding: 10px 0; border-bottom: 1px solid var(--hairline); }
.totals a { padding: 7px 12px; border-radius: 8px; background: var(--accent-soft); color: var(--accent); }
</style>
