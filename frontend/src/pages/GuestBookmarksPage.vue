<template>
  <section v-if="!auth.isAuthenticated" class="bookmarks page-shell">
    <header>
      <RouterLink to="/" class="back">‹ 回到首页</RouterLink>
      <h1>本机收藏</h1>
      <p>游客收藏只保存在当前浏览器。清除站点数据后会丢失，共用设备时请留意隐私。</p>
      <RouterLink class="login" :to="{ name: 'auth', query: { redirect: '/profile/stars' } }">
        登录后可选择导入到账号 →
      </RouterLink>
    </header>
    <LocalArticleList class="block" />
    <ContestBookmarks class="block" />
  </section>
</template>

<script setup>
import { watch } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import LocalArticleList from "../components/LocalArticleList.vue";
import ContestBookmarks from "../components/ContestBookmarks.vue";

const auth = useAuthStore();
const router = useRouter();
// A login in another tab does not run this tab's navigation guard.
watch(() => auth.isAuthenticated, signedIn => {
  if (signedIn) router.replace("/profile/stars");
}, { immediate: true });
</script>

<style scoped>
.bookmarks {
  width: min(100%, 890px);
  margin-inline: auto;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
  padding-block: 14px 42px;
}
header { display: grid; gap: 10px; justify-items: start; }
.back { color: var(--link); font-size: .9rem; font-weight: 600; padding-block: 4px; }
.login { color: var(--link); font-weight: 650; padding-block: 5px; }
.login:hover, .back:hover { text-decoration: underline; }
h1 { margin: 0; font-size: clamp(1.5rem, 4vw, 2rem); }
p { margin: 0; color: var(--text-soft); line-height: 1.65; }
.block {
  border-radius: var(--radius-md);
  border: 1px solid var(--hairline-strong);
  background: var(--surface);
  min-width: 0;
  padding: clamp(12px, 3vw, 24px);
}
</style>
