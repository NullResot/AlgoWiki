<template>
  <section class="missing">
    <h1>这个页面找不到了</h1>
    <p>链接可能已过期。可以用文章名或赛站名搜索，或回首页继续训练。</p>
    <form role="search" @submit.prevent="search">
      <input v-model.trim="query" type="search" class="input" placeholder="例如 二分、ICPC 西安" aria-label="搜索全站" />
      <button class="btn btn-accent" :disabled="!query" type="submit">搜索</button>
    </form>
    <RouterLink to="/">返回训练首页</RouterLink>
  </section>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { RouterLink, useRouter } from "vue-router";

const router = useRouter();
const query = ref("");
function search() {
  if (query.value) router.push({ name: "search", query: { q: query.value } });
}
</script>

<style scoped>
.missing { max-width: 520px; margin: 12vh auto; text-align: center; }
.missing h1 { font-size: clamp(27px, 4vw, 38px); }
.missing p { color: var(--text-soft); }
.missing form { display: flex; align-items: center; gap: 10px; margin: 24px 0; }
.missing input { min-width: 0; }
.missing button { flex: none; min-height: 42px; }
.missing a { color: var(--accent); font-weight: 600; }
</style>
