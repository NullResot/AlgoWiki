<template>
  <section class="proposal-panel" lang="zh-CN">
    <span class="eyebrow">COMMUNITY SIGNAL</span>
    <h2>把明晚的话题交给你</h2>
    <p>提交有争议、有经验价值的问题。AI 先做安全审核，管理员再决定排期。</p>
    <form v-if="auth.isAuthenticated" @submit.prevent="submit">
      <label>话题标题<UInput variant="none" v-model.trim="form.title" maxlength="220" placeholder="例如：赛时先写暴力还是先证明？" /></label>
      <label>为什么值得讨论<UTextarea variant="none" v-model.trim="form.content_md" maxlength="20000" :rows="5" placeholder="补充背景、冲突点或你的观察。" /></label>
      <label>标签<UInput variant="none" v-model.trim="tagText" maxlength="160" placeholder="赛时策略, 训练方法（最多 5 个）" /></label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <UButton variant="ghost" color="neutral" type="submit" :disabled="submitting">{{ submitting ? "AI 审核中" : "提交热门讨论" }}</UButton>
    </form>
    <RouterLink v-else :to="{ name: 'auth' }" class="login-link">登录后提交话题</RouterLink>
    <Transition name="aw-swap">
      <div v-if="result" class="proposal-result" :class="`is-${result.status}`">
        <strong>{{ statusLabel(result.status) }}</strong>
        <span>{{ result.review_note || "投稿已保存，可在这里继续查看状态。" }}</span>
      </div>
    </Transition>

    <div v-if="auth.isAuthenticated && proposals.length" class="proposal-history">
      <div class="proposal-history__head">
        <span>我的近期投稿</span>
        <small>{{ proposals.length }}</small>
      </div>
      <ul>
        <li v-for="item in proposals.slice(0, 5)" :key="item.id" :class="`is-${item.status}`">
          <div class="proposal-history__top">
            <strong>{{ item.title }}</strong>
            <span>{{ statusLabel(item.status) }}</span>
          </div>
          <small v-if="item.review_note">{{ item.review_note }}</small>
        </li>
      </ul>
    </div>
  </section>
</template>

<script setup>
import { reactive, ref, watch } from "vue";
import pulseApi from "../../services/pulse";
import { useAuthStore } from "../../stores/auth";
import { useUiStore } from "../../stores/ui";

const auth = useAuthStore();
const ui = useUiStore();
const form = reactive({ title: "", content_md: "" });
const tagText = ref("");
const submitting = ref(false);
const error = ref("");
watch(error, (message) => { if (message) ui.error(message); }, { flush: "sync" });
const result = ref(null);
const proposals = ref([]);

function tags() {
  return [...new Set(tagText.value.split(/[,，]/).map((item) => item.trim()).filter(Boolean))].slice(0, 5);
}

function statusLabel(status) {
  return { ai_pending: "AI 审核中", admin_pending: "等待管理员排期", scheduled: "已进入每日讨论日程", rejected: "投稿未通过" }[status] || "投稿已保存";
}

async function loadMyProposals() {
  if (!auth.isAuthenticated) {
    proposals.value = [];
    return;
  }
  try {
    const data = await pulseApi.topicProposals();
    proposals.value = Array.isArray(data) ? data : (data?.results || []);
  } catch {
    // 非阻塞：历史列表读取失败不阻断投稿表单
  }
}

watch(
  () => auth.isAuthenticated,
  () => {
    loadMyProposals();
  },
  { immediate: true },
);

async function submit() {
  error.value = "";
  if (form.title.length < 5 || form.content_md.length < 10) {
    error.value = "标题至少 5 个字，说明至少 10 个字。";
    return;
  }
  submitting.value = true;
  try {
    const submitted = await pulseApi.proposeTopic({ ...form, tags: tags() });
    result.value = submitted;
    if (submitted?.status !== "rejected") {
      form.title = "";
      form.content_md = "";
      tagText.value = "";
    }
    await loadMyProposals();
  } catch (requestError) {
    error.value = requestError?.response?.data?.detail || "提交失败，请稍后再试。";
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped>
.proposal-panel { position: sticky; top: 96px; padding: 28px; border: 1px solid var(--ui-border); border-radius: var(--radius-2xl); color: var(--ui-text-highlighted); background: var(--ui-bg); box-shadow: none; }
.eyebrow { color: var(--ui-text-highlighted); font: 600 10px ui-monospace, monospace; letter-spacing: .18em; }
h2 { margin: 12px 0 10px; color: var(--ui-text-highlighted); font: 600 25px/1.35 Georgia, "Songti SC", serif; }
p { color: var(--ui-text-muted); font-size: 14px; line-height: 1.75; }
form { display: grid; gap: 15px; margin-top: 24px; }
label { display: grid; gap: 8px; color: var(--ui-text-muted); font-size: 13px; }
input, textarea { width: 100%; box-sizing: border-box; border: 1px solid var(--ui-border); border-radius: 13px; padding: 12px 14px; color: var(--ui-text-highlighted); background: var(--ui-bg); font: inherit; outline: none; transition: border-color var(--dur-fast) var(--ease-out), box-shadow var(--dur-fast) var(--ease-out); }
input:focus, textarea:focus { border-color: var(--ui-primary); box-shadow: none; }
textarea { resize: vertical; min-height: 118px; }
button, .login-link { min-height: 44px; border: 1px solid var(--ui-border); border-radius: 13px; color: var(--ui-text-highlighted); background: var(--ui-bg-muted); font-weight: 650; cursor: pointer; transition: border-color var(--dur-fast) var(--ease-out), background-color var(--dur-fast) var(--ease-out), transform var(--dur-fast) var(--ease-out), opacity var(--dur-fast) var(--ease-out); }
button:not(:disabled):hover, .login-link:hover { border-color: var(--ui-primary); transform: translate3d(0, -1px, 0); }
button:not(:disabled):active, .login-link:active { transform: scale(0.98); }
button:focus-visible, .login-link:focus-visible { outline: 2px solid var(--ui-primary); outline-offset: 2px; }
button:disabled { cursor: wait; opacity: .65; }
.login-link { display: grid; place-items: center; margin-top: 22px; text-decoration: none; }
.form-error { margin: -4px 0 0; color: var(--ui-text-highlighted); font-size: 12px; }
.proposal-result { display: grid; gap: 5px; margin-top: 18px; padding: 14px; border-left: 2px solid var(--ui-border); border-radius: 0 10px 10px 0; background: var(--ui-bg); color: var(--ui-text-highlighted); font-size: 12px; }
.proposal-result strong { color: var(--ui-text-highlighted); }
.proposal-result.is-rejected { border-left-color: var(--ui-border); background: var(--ui-bg); color: var(--ui-text-highlighted); }
.proposal-result.is-rejected strong { color: var(--ui-text-highlighted); }
.proposal-result.is-scheduled { border-left-color: var(--ui-border); background: var(--ui-bg); }
.proposal-result.is-scheduled strong { color: var(--ui-text-highlighted); }
.proposal-history { margin-top: 20px; padding-top: 16px; border-top: 1px solid var(--ui-border); }
.proposal-history__head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; color: var(--ui-text-highlighted); font-size: 12px; }
.proposal-history__head small { font-variant-numeric: tabular-nums; color: var(--ui-text-muted); }
.proposal-history ul { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
.proposal-history li { display: grid; gap: 4px; padding: 10px 12px; border: 1px solid var(--ui-border); border-radius: var(--radius-lg); background: var(--ui-bg); }
.proposal-history__top { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; font-size: 12px; }
.proposal-history__top strong { color: var(--ui-text-highlighted); font-weight: 600; line-height: 1.4; }
.proposal-history__top span { flex: 0 0 auto; color: var(--ui-text-highlighted); font-size: 11px; }
.proposal-history li.is-rejected .proposal-history__top span { color: var(--ui-text-highlighted); }
.proposal-history li.is-scheduled .proposal-history__top span { color: var(--ui-text-highlighted); }
.proposal-history li small { color: var(--ui-text-muted); font-size: 11px; line-height: 1.5; }
@media (max-width: 980px) { .proposal-panel { position: static; } }
@media (prefers-reduced-motion: reduce) {
  button, .login-link { transition: border-color var(--dur-fast) linear, opacity var(--dur-fast) linear; }
  button:not(:disabled):hover, .login-link:hover, button:not(:disabled):active, .login-link:active { transform: none; }
}
</style>
