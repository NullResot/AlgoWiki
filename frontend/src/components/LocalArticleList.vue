<template>
  <section v-if="!account || entries.length || failed" class="local-saves" :aria-label="account ? '从本机导入文章' : '本机收藏的文章'">
    <h2 v-if="!account">Wiki 文章 <span v-if="!failed">{{ entries.length }} 篇</span></h2>
    <div v-if="failed" class="failed" role="alert">
      无法读取本机收藏，请检查浏览器的存储权限。
      <button type="button" class="btn btn-mini" @click="refresh">重试</button>
    </div>
    <p v-else-if="!entries.length">
      还没有收藏文章。阅读时点击「本机收藏」，下次从这里找回。
      <RouterLink to="/wiki">浏览 Wiki →</RouterLink>
    </p>
    <LocalImportPicker v-else-if="account" :key="account" noun="文章" unit="篇" :options="options"
      :busy="busy" @import="importSelection" @remove="remove" />
    <template v-else>
      <label v-if="entries.length > 4" class="filter">
        <span>在本机收藏中查找</span>
        <input v-model.trim="query" type="search" class="input" placeholder="输入文章标题" />
      </label>
      <ul>
        <li v-for="item in displayed" :key="referenceKey(item)">
          <RouterLink :to="{ name: 'article', params: { id: item.id } }">{{ item.title || "文章 #" + item.id }}</RouterLink>
          <button type="button" class="remove" :aria-label="'移除本机收藏 ' + item.title" @click="remove(item)">移除</button>
        </li>
      </ul>
      <p v-if="!displayed.length">没有匹配的文章。<button class="remove" type="button" @click="query = ''">清空搜索</button></p>
    </template>
    <p v-if="notice" role="status">{{ notice }}</p>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from "vue";
import LocalImportPicker from "./LocalImportPicker.vue";
import { RouterLink } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import api from "../services/api";
import { useLocalArticles, notifyLocalArticleChange } from "../composables/useLocalArticles";
import { articleIdentity, removeLocalCopies } from "../utils/articleBookmarks";
import { extractApiError } from "../utils/format";

const emit = defineEmits(["imported"]);
const auth = useAuthStore();
const ui = useUiStore();
const account = computed(() => auth.isAuthenticated ? auth.user?.id : null);
const { entries, failed, refresh } = useLocalArticles();
const query = ref("");
const busy = ref(false);
const notice = ref("");
const unavailable = ref(new Set());
let closed = false;
onBeforeUnmount(() => { closed = true; });
const referenceKey = (item) => articleIdentity(item) + ":" + item.saved_at;
const options = computed(() => entries.value.map(item => ({
  key: referenceKey(item), label: item.title || "文章 #" + item.id, item,
  disabled: unavailable.value.has(referenceKey(item)), reason: "暂时无法确认公开版本",
})));
const displayed = computed(() => entries.value.filter(item => item.title.toLowerCase().includes(query.value.toLowerCase())));

watch(entries, current => {
  if (current.length <= 4) query.value = "";
});

function remove(item) {
  if (busy.value) return;
  try {
    removeLocalCopies([item]);
    notifyLocalArticleChange();
    if (account.value) ui.success("已移除这篇文章的本机收藏。");
    else notice.value = "已移除这篇文章的本机收藏。";
  } catch {
    ui.error("无法移除，请检查浏览器的存储权限。");
  }
}

async function importSelection(pending) {
  const owner = account.value;
  if (!owner || busy.value || !pending.length) return;
  const confirmed = await ui.confirm({
    title: "导入到当前账号？",
    message: "将核对所选 " + pending.length + " 篇文章并加入「" + auth.user.username + "」的收藏。已撤下的内容会留在本机。",
    confirmText: "确认导入", cancelText: "暂不导入",
  });
  if (!confirmed || closed || owner !== account.value || busy.value) return;
  refresh();
  const current = new Set(entries.value.map(referenceKey));
  if (!pending.every(item => current.has(referenceKey(item)))) {
    notice.value = "本机收藏已变化，请重新核对选择。";
    return;
  }
  busy.value = true;
  notice.value = "";
  try {
    const { data } = await api.post("/articles/import-stars/", {
      account: owner, entries: pending.map(({ id, created_at }) => ({ id, created_at })),
    });
    if (owner !== account.value) return;
    if (data?.account !== owner || !Array.isArray(data.confirmed)) throw new Error("导入结果无法确认，本机收藏仍保留。");
    const accepted = pending.filter(item => data.confirmed.includes(item.id));
    for (const item of pending) {
      if (!data.confirmed.includes(item.id)) unavailable.value.add(referenceKey(item));
    }
    if (accepted.length) {
      emit("imported");
      try {
        removeLocalCopies(accepted);
        notifyLocalArticleChange();
      } catch {
        ui.info("账号已收藏核对通过的文章，本机记录未能移除。");
        return;
      }
    }
    const remaining = pending.length - accepted.length;
    notice.value = remaining
      ? "已同步 " + accepted.length + " 篇。另有 " + remaining + " 篇暂时无法确认公开版本，已保留在本机。"
      : "";
    if (!remaining) ui.success("已同步 " + accepted.length + " 篇文章，新增 " + data.created + " 篇。");
  } catch (error) {
    if (owner === account.value) ui.error(extractApiError(error, "导入未完成，本机收藏仍保留。"));
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.local-saves { min-width: 0; font-size: .91rem; overflow-wrap: anywhere; }
.local-saves h2 { font-size: 1.1rem; margin: 0 0 8px; }
h2 span { margin-left: 6px; color: var(--text-soft); font-size: .9rem; font-weight: 500; font-variant-numeric: tabular-nums; }
p, .failed { color: var(--text-soft); margin: 6px 0; line-height: 1.65; }
li { display: flex; align-items: center; gap: 10px; }
.filter { display: grid; gap: 6px; }
ul { list-style: none; margin: 0; padding: 0; }
li { padding: 8px 0; border-bottom: 1px solid var(--hairline); }
li:last-child { border: none; }
li a { flex: 1; min-width: 0; padding: 7px 0; color: var(--link); font-weight: 600; }
.remove { flex: none; border: none; background: transparent; color: var(--text-soft); font: inherit; padding: 8px; cursor: pointer; }
.remove:hover, a:hover { text-decoration: underline; }
</style>
