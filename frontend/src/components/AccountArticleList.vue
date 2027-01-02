<template>
  <section id="profile-stars" class="saved-articles" aria-labelledby="saved-article-title">
    <div class="headline">
      <h2 id="saved-article-title">收藏的 Wiki 文章</h2>
      <span v-if="!loading && !failure" class="meta tabular-nums" role="status">{{ applied ? "找到 " : "共 " }}{{ count }} 篇</span>
    </div>
    <LocalArticleList @imported="resetSearch" />
    <form v-if="count || applied || query || failure" role="search" aria-label="收藏的 Wiki 文章" @submit.prevent="search">
      <input v-model="query" type="search" class="input" placeholder="搜索标题或摘要" aria-label="搜索收藏的文章" maxlength="96" />
      <button class="btn" type="submit" :disabled="Boolean(changing)">搜索</button>
      <button v-if="applied" class="clear" type="button" :disabled="Boolean(changing)" @click="resetSearch">清除筛选</button>
    </form>
    <p v-if="loading && !items.length" class="meta" role="status">正在读取收藏…</p>
    <div v-if="failure" class="meta" role="alert">
      {{ failure }}
      <button type="button" class="btn btn-mini" @click="load(failedPage)">重试</button>
    </div>
    <p v-if="!items.length && !loading && !failure" class="meta">
      <template v-if="applied">没有找到与「{{ applied }}」匹配的文章。</template>
      <template v-else>还没有收藏文章。阅读时点「收藏」，下次就能在这里找到。<RouterLink to="/wiki">浏览 Wiki →</RouterLink></template>
    </p>
    <ul v-if="items.length">
      <li v-for="item in items" :key="item.id" class="star-row">
        <RouterLink class="star-link" :to="{ name: 'article', params: { id: item.id } }">{{ item.title }}</RouterLink>
        <button class="btn btn-mini" type="button" :disabled="Boolean(changing) || loading"
          :aria-label="'取消收藏 ' + item.title" @click="remove(item)">
          {{ changing === item.id ? "处理中…" : "取消收藏" }}
        </button>
      </li>
    </ul>
    <button v-if="nextPage && !failure" type="button" class="btn" :disabled="loading || Boolean(changing)" @click="load(nextPage)">
      {{ loading ? "加载中…" : "加载更多文章" }}
    </button>
  </section>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from "vue";
import { RouterLink } from "vue-router";

import LocalArticleList from "./LocalArticleList.vue";
import { useRequestControllers } from "../composables/useRequestControllers";
import api, { isRequestCanceled } from "../services/api";
import { setArticleStar, waitForArticleStars } from "../services/articleStars";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { extractApiError } from "../utils/format";

const auth = useAuthStore();
const ui = useUiStore();
const requests = useRequestControllers();
const owner = auth.user?.id;
const items = ref([]);
const count = ref(0);
const nextPage = ref(null);
const loading = ref(true);
const failure = ref("");
const failedPage = ref(1);
const changing = ref(null);
const query = ref("");
const applied = ref("");
let mounted = false;

const sameAccount = () => Boolean(owner && auth.isAuthenticated && auth.user?.id === owner);
async function load(page = 1) {
  if (!mounted || !sameAccount()) return;
  const task = requests.replace("saved");
  loading.value = true;
  failure.value = "";
  const params = { view: "outline", page, page_size: 40 };
  if (applied.value) params.search = applied.value;
  try {
    await waitForArticleStars(owner);
    if (task.signal.aborted || !sameAccount()) return;
    const { data } = await api.get("/articles/starred/", { params, signal: task.signal, __skipAuthRetry: true });
    if (task.signal.aborted || !sameAccount()) return;
    const rows = Array.isArray(data) ? data : data.results;
    if (!Array.isArray(rows)) throw new Error("文章收藏暂时无法读取，请重试。");
    const next = data.next ? Number(new URL(data.next, window.location.origin).searchParams.get("page")) : null;
    if (data.next && (!Number.isSafeInteger(next) || next <= page)) throw new Error("收藏页码异常，请刷新后重试。");
    items.value = page > 1 ? [...items.value, ...rows] : rows;
    count.value = Number.isSafeInteger(data.count) ? data.count : items.value.length;
    nextPage.value = next;
  } catch (error) {
    if (task.signal.aborted || isRequestCanceled(error) || !sameAccount()) return;
    failedPage.value = page;
    failure.value = extractApiError(error, "文章收藏暂时无法读取，请重试。");
  } finally {
    if (requests.release("saved", task)) loading.value = false;
  }
}

function search() {
  applied.value = query.value.trim();
  items.value = [];
  count.value = 0;
  nextPage.value = null;
  return load();
}

function resetSearch() {
  query.value = "";
  return search();
}

async function remove(item) {
  if (!sameAccount() || changing.value || loading.value) return;
  changing.value = item.id;
  try {
    await setArticleStar(owner, item.id, false);
    if (!sameAccount()) return;
    items.value = items.value.filter(row => row.id !== item.id);
    count.value = Math.max(count.value - 1, 0);
    // Offset-based pages shift when a row disappears. Re-read the first page
    // before offering another page, so its first item is never skipped.
    if (nextPage.value || failure.value) load();
    ui.success("已取消收藏「" + item.title + "」", "操作完成", 5000, {
      action: {
        label: "撤销",
        onClick: async () => {
          if (!sameAccount()) return;
          try {
            await setArticleStar(owner, item.id, true);
            if (!sameAccount()) return;
            await load();
            ui.success("已恢复收藏");
          } catch (error) {
            if (sameAccount()) ui.error(extractApiError(error, "恢复收藏失败"));
          }
        },
      },
    });
  } catch (error) {
    if (sameAccount()) ui.error(extractApiError(error, "取消收藏失败"));
  } finally {
    changing.value = null;
  }
}

onMounted(() => {
  mounted = true;
  load();
});
onBeforeUnmount(() => { mounted = false; });
</script>

<style scoped>
.saved-articles { display: grid; gap: 12px; min-width: 0; overflow-wrap: anywhere; }
.headline, form, li { display: flex; align-items: center; gap: 10px; }
.headline, form { justify-content: space-between; flex-wrap: wrap; }
.saved-articles h2 { margin: 0; font-size: 1.125rem; scroll-margin-top: 90px; }
form .input { flex: 1 1 130px; min-width: 0; margin: 0; }
.clear { padding: 6px 0; background: none; border: 0; font: inherit; cursor: pointer; }
.clear, a { color: var(--link); font-size: .92rem; font-weight: 600; }
.clear:hover, a:hover { text-decoration: underline; }
ul { margin: 0; padding: 0; list-style: none; }
li { padding-block: 8px; border-bottom: 1px solid var(--hairline); }
li:last-child { border: none; padding-bottom: 0; }
li a { flex: 1; min-width: 0; padding-block: 7px; line-height: 1.55; }
li .btn { flex: none; }
.meta { margin: 0; color: var(--text-soft); line-height: 1.65; }
</style>
