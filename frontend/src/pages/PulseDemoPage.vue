<template>
  <section class="pulse-page">
    <div class="pulse-noise" aria-hidden="true"></div>
    <header class="pulse-masthead">
      <h1 class="sr-only">今日脉冲</h1>
      <nav class="pulse-tabs" aria-label="今日脉冲视图">
        <UButton variant="ghost" color="neutral" v-for="item in tabs" :key="item.id" :aria-pressed="activeTab === item.id" :class="{ active: activeTab === item.id }" @click="switchTab(item.id)">
          <component :is="item.icon" :size="17" />{{ item.label }}
        </UButton>
        <UButton variant="ghost" color="neutral" class="pulse-reset" type="button" :disabled="pulse.loading" aria-label="刷新" @click="refreshPulse"><RefreshCw :size="16" /><span>刷新</span></UButton>
      </nav>
      <Transition name="signal-result">
        <div v-if="pulse.error" class="pulse-error" role="alert">
          <span>{{ pulse.error.retryable ? "刷新失败" : "提示" }}</span>
          <p>{{ pulse.error.message }}</p>
          <UButton variant="ghost" color="neutral" v-if="pulse.error.retryable" type="button" @click="refreshPulse">重新连接</UButton>
          <UButton variant="ghost" color="neutral" type="button" class="pulse-error__close" aria-label="关闭信号提示" @click="pulse.error = null">×</UButton>
        </div>
      </Transition>
    </header>

    <Transition name="pulse-view" @leave="(_, done) => done()">
      <section v-if="activeTab === 'observatory'" key="observatory" class="observatory" aria-label="今日任务">
        <article id="discussion" class="signal-card signal-card--question" :class="{ complete: pulse.state.communityCompleted }">
          <div class="signal-index">
            <component :is="tasks[0].icon" :size="17" />{{ tasks[0].label }}
            <UBadge v-if="tasks[0].done" variant="soft" size="sm">已完成</UBadge>
          </div>
          <div class="signal-heading">

            <h2>{{ dailyQuestion.title }}</h2>
            <p>{{ dailyQuestion.content_md }}</p>
          </div>
          <div class="signal-tags"><span># 算法竞赛</span><span># 今日观点</span><span># 多回答</span></div>
          <div class="question-stats"><span>{{ dailyQuestion.answer_count || dailyQuestion.answers?.length || 0 }} 个回答</span><span>问题长期开放</span></div>
          <div v-if="!pulse.isAuthenticated" class="auth-signal">
            <span>首次有效回答可获得 1 张换签券</span>
            <RouterLink :to="loginTarget">登录并回答</RouterLink>
          </div>
          <div v-else class="answer-box">
            <UTextarea variant="none"
              v-model="answerDraft"
              :rows="3"
              maxlength="1800"
              placeholder="写下一条判断规则、一个反例，或一次真实的比赛取舍……（Ctrl/Cmd + Enter 发送）"
              @keydown.ctrl.enter.prevent="submitAnswer"
              @keydown.meta.enter.prevent="submitAnswer" />
            <div>
              <small>{{ answerDraft.length }}/1800 · {{ pulse.state.communityCompleted ? "可以继续补充新的回答" : "首次有效回答获得 1 张换签券" }}</small>
              <UButton variant="ghost" color="neutral" type="button" :disabled="pulse.activeAction === 'answer'" @click="submitAnswer">{{ pulse.activeAction === "answer" ? "发送中" : "发布回答" }}</UButton>
            </div>
          </div>
          <div v-if="dailyQuestion.answers?.length" class="answer-preview">
            <article v-for="answer in dailyQuestion.answers.slice(0, 2)" :key="answer.id">
              <strong>{{ answer.author.username }}</strong><p>{{ answer.content_md }}</p>
            </article>
          </div>
        </article>

        <section class="star-stage">
          <div class="star-stage__caption">
            <span>{{ pulse.state.edition?.date || shanghaiTodayKey }}</span>
            <strong>{{ pulse.isComplete ? "星球已点亮" : "今日脉冲" }}</strong>
          </div>
          <DailyPlanet
            :business-date="pulse.state.edition?.date || shanghaiTodayKey"
            :progress="pulse.progressCount"
          />
          <div class="star-stage__legend">
            <span :class="{ active: pulse.state.communityCompleted }"><i class="gold"></i>知识核心</span>
            <span :class="{ active: pulse.state.challengeCompleted }"><i class="cyan"></i>训练轨道</span>
            <span :class="{ active: pulse.state.pollCompleted }"><i class="violet"></i>观点纹理</span>
          </div>
        </section>

        <article id="challenge" class="signal-card signal-card--challenge" :class="{ complete: pulse.state.challengeCompleted }">
          <div class="signal-index">
            <component :is="tasks[1].icon" :size="17" />{{ tasks[1].label }}
            <UBadge v-if="tasks[1].done" variant="soft" size="sm">已完成</UBadge>
          </div>
          <div class="signal-heading">

            <h2>今天，你要点亮哪条训练轨道？</h2>
            <p>单题训练或整场模拟赛，选定后可在同一模式内换签两次。</p>
          </div>

          <Transition name="signal-result" mode="out-in">
            <div v-if="!pulse.isAuthenticated" class="auth-signal auth-signal--challenge">
              <span>绑定 Codeforces 后，按你的 Rating 匹配题目。</span>
              <RouterLink :to="loginTarget">登录并挑战</RouterLink>
            </div>

            <div v-else-if="!pulse.state.binding?.is_active" class="binding-panel">
              <div class="binding-panel__head"><span>CODEFORCES IDENTITY</span><strong>绑定 Codeforces 账号</strong></div>
              <template v-if="pulse.state.pendingVerification && !pulse.bindingCountdown.expired && !editingHandle">
                <p>正在验证 <b>{{ pulse.state.pendingVerification.handle }}</b>：请在 <b>{{ pulse.bindingCountdown.label }}</b> 内重新 AC <a href="https://codeforces.com/problemset/problem/4/A" target="_blank" rel="noopener">CF 4A Watermelon</a>。</p>
                <small>只检查新的公开 AC 提交，不需要密码、API Key 或代码注释。</small>
                <div class="binding-actions">
                  <UButton variant="ghost" color="neutral" class="primary-action" type="button" :disabled="pulse.activeAction === 'bind-verify'" @click="verifyBinding">{{ pulse.activeAction === "bind-verify" ? "正在读取提交" : "我已 AC，开始验证" }}</UButton>
                  <UButton variant="ghost" color="neutral" class="secondary-action" type="button" :disabled="Boolean(pulse.activeAction)" @click="switchHandleMode(true)">更换 Handle</UButton>
                </div>
              </template>
              <template v-else>
                <p v-if="pulse.state.isCooling">该 Handle 仍处于转移冷却期，原用户可以直接重新绑定。</p>
                <label><span>Codeforces Handle</span><UInput variant="none" v-model.trim="codeforcesHandle" maxlength="24" placeholder="例如 Tourist" @keyup.enter="beginBinding" /></label>
                <div class="binding-actions">
                  <UButton variant="ghost" color="neutral" class="primary-action" type="button" :disabled="pulse.activeAction === 'bind-start'" @click="beginBinding">{{ pulse.activeAction === "bind-start" ? "正在校准" : "生成 10 分钟验证窗口" }}</UButton>
                  <UButton variant="ghost" color="neutral" v-if="editingHandle && pulse.state.pendingVerification && !pulse.bindingCountdown.expired" class="secondary-action" type="button" @click="switchHandleMode(false)">返回验证</UButton>
                </div>
              </template>
            </div>

            <div v-else-if="!pulse.currentChallenge" class="mode-grid">
              <UButton variant="ghost" color="neutral" class="mode-card mode-card--a" :class="{ choosing: choosingMode === 'A' }" type="button" :disabled="Boolean(pulse.activeAction)" :aria-busy="choosingMode === 'A'" @click="chooseMode('A')">
                <span class="mode-letter">A</span><small>2 TO 5 MIN ENTRY</small><strong>Rating + 300 单题</strong>
                <p>从 {{ pulse.state.binding.handle }} 尚未 AC 的题目中抽取，难度限定 800 至 3500。</p>
                <em>完成 +1 分 <b>{{ choosingMode === "A" ? "正在连接 Codeforces…" : "选择 A →" }}</b></em>
              </UButton>
              <UButton variant="ghost" color="neutral" class="mode-card mode-card--b" :class="{ choosing: choosingMode === 'B' }" type="button" :disabled="Boolean(pulse.activeAction)" :aria-busy="choosingMode === 'B'" @click="chooseMode('B')">
                <span class="mode-letter">B</span><small>FULL CONTEST ORBIT</small><strong>按 Rating 抽取整场 VP</strong>
                <p>比赛必须一题未做，完成至少 n-2 题；最晚可延续到次日 04:00。</p>
                <em>完成 +3 分 <b>{{ choosingMode === "B" ? "正在连接 Codeforces…" : "选择 B →" }}</b></em>
              </UButton>
            </div>

            <div v-else :key="pulse.currentChallenge.id || pulse.currentChallenge.target_key" class="challenge-draw">
              <div class="challenge-draw__top"><span class="challenge-mode">MODE {{ pulse.currentChallenge.mode }}</span><span>已锁定 · 截止 {{ deadlineLabel }}</span></div>
              <div class="challenge-code"><span>{{ challengeView.code }}</span><strong>{{ challengeView.title }}</strong></div>
              <div class="challenge-facts">
                <span v-if="pulse.currentChallenge.mode === 'A'">难度 <strong>{{ challengeView.rating }}</strong></span>
                <span v-else>题目 <strong>{{ challengeView.tasks }}</strong></span>
                <span v-if="pulse.currentChallenge.mode === 'B'">达标 <strong>{{ challengeView.target }}/{{ challengeView.tasks }}</strong></span>
                <span>换签 <strong>{{ pulse.currentChallenge.rerolls_used }}/2</strong></span>
              </div>
              <p>{{ challengeView.note }}</p>
              <div class="signal-tags"><span># {{ pulse.currentChallenge.mode === "A" ? "未 AC" : "整场 VP" }}</span><span># 公开提交验证</span></div>
              <a
                v-if="challengeView.url"
                class="challenge-link"
                :href="challengeView.url"
                target="_blank"
                rel="noopener noreferrer"
              >在 Codeforces 打开目标 ↗</a>
              <div v-if="pulse.currentChallenge.status !== 'completed'" class="challenge-actions">
                <UButton variant="ghost" color="neutral" class="secondary-action" type="button" :disabled="!pulse.canReroll || Boolean(pulse.activeAction)" @click="rerollChallenge">{{ pulse.activeAction === "reroll" ? "正在重新抽取…" : "⌁ 同模式换签" }}</UButton>
                <UButton variant="ghost" color="neutral" class="primary-action" type="button" :disabled="Boolean(pulse.activeAction)" @click="completeChallenge">{{ pulse.activeAction === "check" ? "读取 Codeforces" : "检测完成状态" }}</UButton>
              </div>
              <div v-else class="challenge-complete">✓ 训练轨道已稳定 · +{{ pulse.currentChallenge.points_awarded }} 分</div>
            </div>
          </Transition>
        </article>

        <article id="poll" class="signal-card signal-card--poll" :class="{ complete: pulse.state.pollCompleted }">
          <div class="signal-index">
            <component :is="tasks[2].icon" :size="17" />{{ tasks[2].label }}
            <UBadge v-if="tasks[2].done" variant="soft" size="sm">已完成</UBadge>
          </div>
          <div class="poll-copy"><h2>{{ dailyPoll.prompt }}</h2><p>{{ pulse.state.pollCompleted ? "今日投票结果" : pulse.isAuthenticated ? "投票后可查看大家的选择。" : "登录后可投票并查看结果。" }}</p></div>
          <div class="poll-options">
            <UButton variant="ghost" color="neutral"
              v-for="option in pulse.pollResults"
              :key="option.id"
              type="button"
              :class="[`poll-option--${option.tone}`, { selected: dailyPoll.selected_option_id === option.id }]"
              :disabled="pulse.state.pollCompleted || Boolean(pulse.activeAction)"
              @click="vote(option.id)"
            >
              <span><i></i><strong>{{ option.label }}</strong><em v-if="pulse.state.pollCompleted">{{ option.percent }}%</em></span>
              <span v-if="pulse.state.pollCompleted" class="poll-bar"><i :style="{ '--bar-scale': option.percent / 100 }"></i></span>
            </UButton>
          </div>
        </article>

        <aside class="orbit-log" aria-live="polite">
          <span>今日进度</span>
          <div class="orbit-log__line"><i :style="{ '--bar-scale': pulse.progressCount / 3 }"></i></div>
          <strong>{{ pulse.isComplete ? "今日星图已写入" : "已完成 " + pulse.progressCount + " / 3" }}</strong>
          <p>{{ pulse.isComplete ? "明天 00:00 更新任务。" : "每完成一项任务，星球都会发生变化。" }}</p>
        </aside>
      </section>

      <PulseAtlasPanel
        v-else-if="activeTab === 'atlas'"
        key="atlas"
        :progress="pulse.progressCount"
        :atlas="pulse.atlas"
        :wallet="pulse.state.wallet"
        :pending-makeup="pulse.state.pendingMakeup"
        :busy-action="pulse.activeAction"
        class="pulse-view-panel"
        @makeup="createMakeup"
        @redeem="redeemCode"
        @check-makeup="checkMakeup"
      />
      <PulseRankingPanel
        v-else
        key="ranking"
        :entries="pulse.rankings"
        :pagination="pulse.rankingPage"
        :rating="pulse.state.binding?.rating"
        :loading="rankingLoading"
        :error="rankingError"
        class="pulse-view-panel"
        @change="loadRankingPage"
      />
    </Transition>

    <Transition name="pulse-toast"><div v-if="toastMessage" class="pulse-toast" role="status"><span>✦</span>{{ toastMessage }}</div></Transition>
  </section>
</template>

<script setup>
import { Activity, Orbit, Trophy, RefreshCw, MessageCircle, Target, ChartColumn } from "@lucide/vue";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import PulseAtlasPanel from "../components/pulse-demo/PulseAtlasPanel.vue";
import DailyPlanet from "../components/pulse-demo/DailyPlanet.vue";
import PulseRankingPanel from "../components/pulse-demo/PulseRankingPanel.vue";
import { getRatingBand, getShanghaiDateKey } from "../features/pulse/pulseState";
import { useAuthStore } from "../stores/auth";
import { usePulseStore } from "../stores/pulse";
import { useUiStore } from "../stores/ui";
import { sanitizeHref } from "../utils/url";

const pulse = usePulseStore();
const auth = useAuthStore();
const ui = useUiStore();
const activeTab = ref("observatory");
const answerDraft = ref("");
const codeforcesHandle = ref("");
const choosingMode = ref("");
const editingHandle = ref(false);
const rankingLoading = ref(false);
const rankingError = ref("");
const toastMessage = ref("");
let toastTimer = null;
const authSessionKey = computed(() => auth.token || "anonymous");
const shanghaiTodayKey = computed(() => getShanghaiDateKey());

const loginTarget = { name: "auth", query: { redirect: "/pulse" } };
const tabs = [
  { id: "observatory", icon: Activity, label: "今夜观测台" },
  { id: "atlas", icon: Orbit, label: "我的星图" },
  { id: "ranking", icon: Trophy, label: "脉冲排行" },
];
const tasks = computed(() => [
  { id: "discussion", icon: MessageCircle, label: "今日讨论", done: pulse.state.communityCompleted },
  { id: "challenge", icon: Target, label: "每日挑战", done: pulse.state.challengeCompleted },
  { id: "poll", icon: ChartColumn, label: "今日投票", done: pulse.state.pollCompleted },
]);

const dailyQuestion = computed(() => pulse.state.edition?.question || { title: "正在接收今日话题", content_md: "请稍候。", answers: [] });
const dailyPoll = computed(() => pulse.state.edition?.poll || { prompt: "正在接收今日争议", options: [] });
const challengeView = computed(() => {
  const assignment = pulse.currentChallenge;
  const target = assignment?.target || {};
  if (!assignment) return {};
  const safeUrl = sanitizeHref(target.url, { allowRelative: false });
  if (assignment.mode === "A") {
    return {
      code: `CF ${target.contest_id || ""}${target.index || ""}`,
      title: target.name || assignment.target_key,
      rating: target.rating,
      note: `按 Rating ${assignment.rating_snapshot} 抽取，目标档位 ${target.requested_rating || target.rating}。`,
      url: safeUrl,
    };
  }
  return {
    code: target.name || assignment.target_key,
    title: `${String(target.division || "VP").toUpperCase()} Virtual Participation`,
    tasks: target.problem_count,
    target: target.required_solved,
    note: "该场比赛此前没有任何提交，必须使用 Codeforces Virtual 参赛并完成达标题数。",
    url: safeUrl,
  };
});
const deadlineLabel = computed(() => {
  const value = pulse.currentChallenge?.deadline_at;
  if (!value) return "次日 04:00";
  return new Intl.DateTimeFormat("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Shanghai" }).format(new Date(value));
});

onMounted(async () => {
  await pulse.initialize(authSessionKey.value).catch(() => {});
  codeforcesHandle.value = pulse.state.binding?.handle || "";
});

watch(authSessionKey, async (nextSessionKey, previousSessionKey) => {
  if (nextSessionKey === previousSessionKey) return;
  await pulse.initialize(nextSessionKey).catch(() => {});
  codeforcesHandle.value = pulse.state.binding?.handle || "";
});

onBeforeUnmount(() => window.clearTimeout(toastTimer));

function notify(message) {
  toastMessage.value = message;
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => (toastMessage.value = ""), 2600);
}

async function run(action, successMessage) {
  try {
    await action();
    pulse.error = null;
    if (successMessage) notify(successMessage);
    return true;
  } catch {
    if (!pulse.error?.message) {
      notify("信号暂时没有抵达，请稍后重试");
    }
    return false;
  }
}

async function submitAnswer() {
  if (!answerDraft.value.trim()) return notify("先写下一条观察，再发射信号");
  const sent = await run(() => pulse.answerQuestion(answerDraft.value), "回答已发布，知识核心已更新");
  if (sent) answerDraft.value = "";
}

function switchHandleMode(next) {
  editingHandle.value = Boolean(next);
  if (editingHandle.value) {
    codeforcesHandle.value = pulse.state.pendingVerification?.handle || pulse.state.binding?.handle || "";
  }
}

async function beginBinding() {
  if (!codeforcesHandle.value.trim()) return notify("请先输入 Codeforces Handle");
  const started = await run(() => pulse.startBinding(codeforcesHandle.value), "验证窗口已生成，请前往 AC CF 4A");
  if (started) editingHandle.value = false;
}

async function verifyBinding() {
  await run(() => pulse.verifyBinding(), "Codeforces 身份校准完成");
}

async function chooseMode(mode) {
  if (pulse.activeAction) return;
  const confirmed = await ui.confirm({
    title: `锁定今日 MODE ${mode}`,
    message: mode === "A"
      ? "选择 MODE A（Rating + 300 单题，完成 +1 分）后，今日挑战模式将锁定，不可切换为 MODE B。"
      : "选择 MODE B（整场 Virtual 参赛，完成 +3 分）后，今日挑战模式将锁定，不可切换为 MODE A。",
    confirmText: `确认选择 MODE ${mode}`,
    cancelText: "再想想",
  });
  if (!confirmed) return;
  choosingMode.value = mode;
  try {
    await run(() => pulse.chooseChallenge(mode), `MODE ${mode} 已锁定，今日只能在该模式内换签`);
  } finally {
    choosingMode.value = "";
  }
}

async function rerollChallenge() {
  if (!pulse.canReroll) return notify("今日换签次数或换签券已用尽");
  const confirmed = await ui.confirm({
    title: "确认同模式换签",
    message: `将消耗 1 张换签券并在 MODE ${pulse.state.challengeMode} 内重新抽取一道题目，原题目不再保留。`,
    confirmText: "确认换签",
    cancelText: "取消",
  });
  if (!confirmed) return;
  await run(() => pulse.rerollChallenge(), `已在 MODE ${pulse.state.challengeMode} 内切换挑战`);
}

async function completeChallenge() {
  await run(() => pulse.checkChallenge(), "Codeforces 完成证据已写入训练轨道");
}

async function createMakeup(targetDate, kind) {
  const isSuper = kind === "super";
  const confirmed = await ui.confirm({
    title: isSuper ? "确认使用超级补签卡" : "确认生成补签任务",
    message: isSuper
      ? `将为 ${targetDate} 直接消耗 1 张超级补签卡并写入签到轨迹与积分，操作不可撤销。`
      : `将为 ${targetDate} 消耗 1 张普通补签卡并生成一道补签题目，完成后可修复该日轨迹。`,
    confirmText: isSuper ? "确认超级补签" : "确认生成补签",
    cancelText: "取消",
    danger: isSuper,
  });
  if (!confirmed) return;
  const message = isSuper ? "超级补签已完成，轨迹和 1 积分已写入" : "补签题已生成，请 AC 后回来检测";
  const created = await run(() => pulse.createMakeup(targetDate, kind), message);
  if (created) await pulse.loadAtlas().catch(() => {});
}

async function checkMakeup(assignmentId) {
  const completed = await run(() => pulse.checkAssignment(assignmentId), "补签验证通过，轨迹和 1 积分已写入");
  if (completed) await pulse.loadAtlas().catch(() => {});
}

async function redeemCode(code, onSuccess) {
  const redeemed = await run(() => pulse.redeem(code), "兑换成功，道具已经写入账户");
  if (redeemed) {
    if (typeof onSuccess === "function") onSuccess();
    await pulse.loadAtlas().catch(() => {});
  }
}

async function vote(optionId) {
  if (!pulse.isAuthenticated) return notify("请先登录再投票");
  await run(() => pulse.vote(optionId), "你的立场已写入今日星体纹理");
}

async function refreshPulse() {
  await run(() => pulse.fetchToday(), "信号已与服务器同步");
}

async function switchTab(tab) {
  activeTab.value = tab;
  if (tab === "atlas" && pulse.isAuthenticated) await pulse.loadAtlas().catch(() => {});
  if (tab === "ranking") await loadRankingPage();
}

async function loadRankingPage({ scope = "global", page = 1, pageSize = 20 } = {}) {
  const params = { page, page_size: pageSize };
  rankingError.value = "";
  if (scope === "rating") {
    const band = getRatingBand(pulse.state.binding?.rating);
    if (!band) return notify("绑定 Codeforces 后才能查看 Rating 分段榜");
    rankingLoading.value = true;
    try {
      await pulse.loadRankings({ ...params, rating_min: band.min, rating_max: band.max });
    } catch {
      rankingError.value = pulse.error?.message || "排行榜暂时无法加载，请稍后重试。";
    } finally {
      rankingLoading.value = false;
    }
    return;
  }
  if (scope === "school") {
    const schoolName = auth.user?.school_name;
    if (!schoolName) return notify("个人资料中还没有学校信息");
    rankingLoading.value = true;
    try {
      await pulse.loadRankings({ ...params, school_name: schoolName });
    } catch {
      rankingError.value = pulse.error?.message || "排行榜暂时无法加载，请稍后重试。";
    } finally {
      rankingLoading.value = false;
    }
    return;
  }
  rankingLoading.value = true;
  try {
    await pulse.loadRankings(params);
  } catch {
    rankingError.value = pulse.error?.message || "排行榜暂时无法加载，请稍后重试。";
  } finally {
    rankingLoading.value = false;
  }
}
</script>

<style scoped>
.pulse-page {
  --pulse-gold: #e2b45d;
  --pulse-cyan: #5ccdf4;
  --pulse-violet: #9f86ff;
  --pulse-text-xs: 12px;
  --pulse-text-sm: 14px;
  --pulse-text-md: 15px;
  position: relative;
  isolation: isolate;
  min-height: calc(100vh - var(--header-height, 64px));
  padding: 0 clamp(14px, 3vw, 46px) 40px;
  overflow: hidden;
  color: var(--ui-text-highlighted);
  background:
    var(--ui-bg);
}

.pulse-noise {
  position: absolute;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  opacity: 0.35;
  background-image:
    radial-gradient(circle at 15% 18%, rgba(255,255,255,.75) 0 1px, transparent 1.4px),
    radial-gradient(circle at 72% 12%, rgba(255,255,255,.5) 0 1px, transparent 1.3px),
    radial-gradient(circle at 88% 44%, rgba(255,255,255,.45) 0 1px, transparent 1.3px),
    radial-gradient(circle at 38% 67%, rgba(255,255,255,.28) 0 1px, transparent 1.3px);
  background-size: 230px 230px, 310px 310px, 270px 270px, 190px 190px;
}

.pulse-masthead { position: relative; max-width: 1480px; margin: 0 auto; padding-top: clamp(12px, 2vw, 24px); }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
.pulse-tabs { display: flex; min-height: 52px; align-items: center; gap: 5px; padding: 5px; border-top: 1px solid var(--ui-border); border-bottom: 1px solid var(--ui-border); }
.pulse-tabs button { display: inline-flex; min-height: 40px; align-items: center; gap: 10px; border: 0; padding: 11px 16px; border-radius: 9px; color: var(--ui-text-highlighted); background: transparent; font: inherit; font-size: var(--pulse-text-md); cursor: pointer; transition: color .18s ease, background-color .18s ease, transform .18s cubic-bezier(.2,.8,.2,1); }
.pulse-tabs button span { color: var(--ui-text-highlighted); font:inherit; }
.pulse-tabs button.active { color: var(--ui-primary-text); background: var(--ui-color-primary-50); }

.pulse-tabs .pulse-reset { margin-left: auto; color: var(--ui-text-highlighted); }
.pulse-tabs button:hover { color:var(--ui-primary); background:var(--ui-bg-accented); }
.pulse-tabs button:active { transform:scale(.97); }
.pulse-tabs button:disabled { opacity:.45; cursor:wait; }
.pulse-error { position:absolute; z-index:8; right:0; bottom:-48px; display:flex; align-items:center; gap:10px; max-width:min(560px,90vw); padding:9px 11px; border:1px solid var(--ui-border); border-radius:10px; color:var(--ui-text-highlighted); background:var(--ui-bg); box-shadow:none; }
.pulse-error span { color:var(--ui-text-highlighted); font-size:var(--pulse-text-xs); letter-spacing:.13em; white-space:nowrap; }.pulse-error p { margin:0; color:var(--ui-text-muted); font-size:var(--pulse-text-sm); }.pulse-error button { min-height:36px; border:0; border-radius:7px; padding:6px 10px; color:var(--ui-text-highlighted); background:var(--ui-bg-muted); font-size:var(--pulse-text-xs); font-weight:800; cursor:pointer; }
.pulse-error .pulse-error__close { width:28px; min-height:28px; padding:0; color:var(--ui-text-highlighted); background:var(--ui-bg); font-size:16px; line-height:1; }
.pulse-error .pulse-error__close:hover { color:var(--ui-primary); background:var(--ui-bg-accented); }

.observatory { max-width: 1480px; margin: 0 auto; padding: clamp(24px, 3vw, 42px) 0; display: grid; grid-template-columns: minmax(280px, 1fr) minmax(330px, .92fr) minmax(300px, 1fr); grid-template-areas: "question star challenge" "poll poll orbit"; gap: clamp(14px, 1.5vw, 22px); align-items: stretch; }
.signal-card, .orbit-log { position: relative; overflow: hidden; border: 1px solid var(--ui-border); border-radius: var(--radius-2xl); background: linear-gradient(155deg,var(--ui-bg-muted),var(--ui-bg) 50%); box-shadow: none; }
.signal-card { padding: clamp(20px, 2.2vw, 30px); }
.signal-card.complete { border-color:var(--ui-color-primary-200); }
.signal-card--question {
  grid-area: question;
  background:
    linear-gradient(155deg,var(--ui-bg-muted),var(--ui-bg) 50%);
}
.signal-card--challenge {
  grid-area: challenge;
  background:
    linear-gradient(155deg,var(--ui-bg-muted),var(--ui-bg) 50%);
}
.signal-card--poll {
  grid-area: poll;
  display: grid;
  grid-template-columns: 130px minmax(230px, .72fr) minmax(360px, 1.28fr);
  gap: 24px;
  align-items: center;
  background:
    linear-gradient(155deg,var(--ui-bg-muted),var(--ui-bg) 50%);
}
.signal-index { color:var(--ui-primary-text); font-size:14px; font-weight:600; display: flex; align-items: center; gap: 9px; margin-bottom: 21px; }
.signal-index > span { color: var(--ui-text-highlighted); font: 700 13px Georgia,serif; }
.signal-index i { width: 24px; height: 1px; background: var(--ui-bg); }
.signal-index small { color: var(--ui-text-muted); font-size: var(--pulse-text-xs); letter-spacing: .13em; }
.complete .signal-index small { color: var(--ui-primary); }
.signal-heading > span, .poll-copy > span { color: var(--pulse-gold); font-size: var(--pulse-text-xs); letter-spacing: .14em; }
.signal-heading h2, .poll-copy h2 { margin: 9px 0 12px; color: var(--ui-text-highlighted); font: 600 clamp(21px,2.1vw,30px)/1.22 Georgia,"Songti SC",serif; }
.signal-heading p, .poll-copy p { margin: 0; color: var(--ui-text-muted); font-size: 13px; line-height: 1.72; text-wrap: pretty; }
.signal-tags { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 16px; }
.signal-tags span { padding: 6px 9px; border-radius: 999px; color: var(--ui-text-highlighted); background: var(--ui-bg-muted); font-size: var(--pulse-text-xs); }
.question-stats { display: flex; gap: 14px; margin: 19px 0 9px; color: var(--ui-text-highlighted); font-size: var(--pulse-text-xs); }
.answer-box { overflow: hidden; border: 1px solid var(--ui-border); border-radius: 13px; background: var(--ui-bg); }
.answer-box textarea { width: 100%; resize: none; border: 0; outline: 0; padding: 13px; color: var(--ui-text-highlighted); background: transparent; font: inherit; font-size: 13px; line-height: 1.7; }
.answer-box textarea::placeholder { color: var(--ui-text-muted); }
.answer-box > div { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 8px 8px 8px 12px; border-top: 1px solid var(--ui-border); }
.answer-box small { color: var(--ui-text-muted); font-size: var(--pulse-text-xs); }
.answer-box button, .primary-action { min-height: 40px; border: 0; border-radius: var(--radius-md); padding: 9px 13px; color: var(--ui-text-highlighted); background: var(--pulse-gold); font: inherit; font-size: var(--pulse-text-sm); font-weight: 800; cursor: pointer; }
.answer-box button:disabled,.primary-action:disabled { opacity:.45; cursor:wait; }
.answer-preview { display:grid; gap:6px; margin-top:8px; }
.answer-preview article { min-width:0; padding:8px 10px; border-left:2px solid var(--ui-border); border-radius:0 8px 8px 0; background:var(--ui-bg); }
.answer-preview strong { color:var(--ui-text-highlighted); font-size:var(--pulse-text-xs); }.answer-preview p { overflow:hidden; margin:4px 0 0; color:var(--ui-text-muted); font-size:var(--pulse-text-xs); line-height:1.6; white-space:nowrap; text-overflow:ellipsis; }
.auth-signal { display:flex; align-items:center; justify-content:space-between; gap:14px; margin-top:18px; padding:14px; border:1px solid var(--ui-border); border-radius:12px; color:var(--ui-text-highlighted); background:var(--ui-bg-muted); font-size:var(--pulse-text-sm); line-height:1.65; }
.auth-signal a { flex:0 0 auto; padding:8px 10px; border-radius:8px; color:white; background:var(--ui-primary-text); text-decoration:none; font-weight:600; }
.auth-signal a:hover {background:var(--ui-color-primary-800);}
.auth-signal--challenge {display:flex;}
.answer-complete { margin-top: 18px; padding: 15px; border: 1px solid var(--ui-primary); border-radius: 13px; background: var(--ui-bg-accented); }
.answer-complete span { color: var(--ui-primary); font-size: var(--pulse-text-sm); font-weight: 750; }
.answer-complete p { margin: 10px 0; color: var(--ui-primary); font-size: 13px; line-height: 1.7; }
.answer-complete small { color: var(--ui-primary); font-size: var(--pulse-text-xs); }

.star-stage { grid-area: star; position: relative; min-height: 510px; display: grid; place-items: center; overflow: hidden; border: 1px solid rgba(255,255,255,.06); border-radius: var(--radius-2xl); background: radial-gradient(circle,rgba(65,79,111,.12),transparent 60%); }
.star-stage__caption { position:absolute; top:21px; left:22px; display:grid; gap:4px; z-index:2; }
.star-stage__caption span { color:#647086; font-size:var(--pulse-text-xs); letter-spacing:.14em; }
.star-stage__caption strong { color:var(--ui-text-toned); font-size:var(--pulse-text-sm); }
.star-stage__legend { position:absolute; bottom:18px; left:50%; transform:translateX(-50%); display:flex; gap:12px; white-space:nowrap; }
.star-stage__legend span { display:flex; align-items:center; gap:5px; color:#647187; font-size:var(--pulse-text-xs); }
.star-stage__legend span.active { color:var(--ui-primary-text); }
.star-stage__legend i { width:5px; height:5px; border-radius:50%; background:#455065; }
.star-stage__legend .gold { background:#dfae54; }.star-stage__legend .cyan { background:#50c7f3; }.star-stage__legend .violet { background:#987bf3; }

.mode-grid { display: grid; gap: 9px; margin-top: 20px; }
.mode-card { position: relative; display: grid; grid-template-columns: auto 1fr; gap: 4px 12px; width: 100%; padding: 15px; border: 1px solid var(--ui-border); border-radius: 13px; color: var(--ui-text-highlighted); background: var(--ui-bg); text-align: left; cursor: pointer; }
.mode-card:hover { border-color: var(--ui-primary-text); background: var(--ui-color-primary-50); }
.mode-card:disabled { cursor: wait; }
.mode-card:not(.choosing):disabled { opacity: .46; }
.mode-card.choosing { opacity: 1; border-color: var(--ui-border); background: var(--ui-bg); box-shadow: none; }
.mode-card.choosing b { display: inline-flex; align-items: center; gap: 7px; }
.mode-card.choosing b::before { width: 7px; height: 7px; border-radius: 50%; background: currentColor; box-shadow: 0 0 12px currentColor; content: ""; animation: mode-signal 1s ease-in-out infinite; }
.mode-letter { grid-row: 1 / 5; width: 36px; height: 36px; display:grid; place-items:center; border-radius:50%; color:var(--ui-text-highlighted); background:var(--ui-bg); font:700 15px Georgia,serif; }
.mode-card small { color:var(--ui-text-muted); font-size:10px; letter-spacing:.11em; }
.mode-card strong { color:var(--ui-text-highlighted); font-size:var(--pulse-text-md); }
.mode-card p { margin:3px 0; color:var(--ui-text-muted); font-size:var(--pulse-text-sm); line-height:1.65; }
.mode-card em { display:flex; justify-content:space-between; color:var(--ui-text-highlighted); font-size:var(--pulse-text-xs); font-style:normal; }.mode-card b { color:var(--ui-text-highlighted); }
.mode-card--b .mode-letter { background:var(--ui-bg); }
.mode-card--b b { color:var(--ui-text-highlighted); }
@keyframes mode-signal { 0%, 100% { opacity: .35; transform: scale(.75); } 50% { opacity: 1; transform: scale(1); } }
.binding-panel { display:grid; gap:11px; margin-top:17px; padding:15px; border:1px solid var(--ui-border); border-radius:14px; background:var(--ui-bg); }
.binding-panel__head { display:grid; gap:4px; }.binding-panel__head span { color:var(--ui-text-highlighted); font-size:10px; letter-spacing:.14em; }.binding-panel__head strong { color:var(--ui-text-highlighted); font:600 20px Georgia,"Songti SC",serif; }
.binding-panel p { margin:0; color:var(--ui-text-muted); font-size:var(--pulse-text-sm); line-height:1.7; }.binding-panel p b { color:var(--ui-text-muted); font:600 15px Georgia,serif; }.binding-panel p a { color:var(--ui-text-muted); }.binding-panel > small { color:var(--ui-text-muted); font-size:var(--pulse-text-xs); line-height:1.65; }
.binding-panel label { display:grid; gap:6px; color:var(--ui-text-muted); font-size:var(--pulse-text-xs); }.binding-panel input { width:100%; min-height:42px; border:1px solid var(--ui-border); border-radius:9px; outline:0; padding:10px 11px; color:var(--ui-text-highlighted); background:var(--ui-bg); font:inherit; font-size:13px; }.binding-panel input:focus { border-color:var(--ui-primary); box-shadow:none; }
.binding-actions { display:flex; flex-wrap:wrap; gap:8px; }
.binding-actions .primary-action { flex:1 1 180px; }
.binding-actions .secondary-action { padding:0 12px; }
.challenge-draw { margin-top: 20px; }
.challenge-draw__top { display:flex; justify-content:space-between; gap:10px; color:var(--ui-text-highlighted); font-size:var(--pulse-text-xs); }
.challenge-mode { color:var(--ui-text-highlighted); letter-spacing:.12em; }
.challenge-code { display:grid; gap:6px; padding:20px 0 15px; border-bottom:1px solid var(--ui-border); }
.challenge-code span { color:var(--ui-text-highlighted); font-size:var(--pulse-text-sm); }.challenge-code strong { color:var(--ui-text-highlighted); font:600 24px/1.18 Georgia,serif; }
.challenge-facts { display:flex; gap:9px; margin:13px 0; }.challenge-facts span { padding:7px 9px; border-radius:8px; color:var(--ui-text-highlighted); background:var(--ui-bg); font-size:var(--pulse-text-xs); }.challenge-facts strong { color:var(--ui-text-highlighted); }
.challenge-draw > p { margin:0; color:var(--ui-text-muted); font-size:var(--pulse-text-sm); line-height:1.68; }
.challenge-link { display:inline-flex; margin-top:10px; color:var(--ui-text-highlighted); font-size:var(--pulse-text-xs); text-decoration:none; }.challenge-link:hover { color:var(--ui-primary); }
.challenge-actions { display:grid; grid-template-columns:1fr 1.25fr; gap:8px; margin-top:17px; }
.secondary-action { min-height:40px; border:1px solid var(--ui-border); border-radius:8px; color:var(--ui-text-highlighted); background:transparent; font:inherit; font-size:var(--pulse-text-sm); cursor:pointer; }.secondary-action:disabled { opacity:.35; cursor:not-allowed; }
.challenge-complete { margin-top:17px; padding:12px; border-radius:10px; color:var(--ui-primary); background:var(--ui-bg-accented); font-size:var(--pulse-text-sm); text-align:center; }

.signal-card--poll .signal-index { margin:0; }
.poll-copy h2 { font-size:25px; }
.poll-options { display:grid; gap:8px; }
.poll-options button { display:grid; min-height:44px; gap:7px; width:100%; padding:11px 13px; border:1px solid var(--ui-border); border-radius:10px; color:var(--ui-text-highlighted); background:var(--ui-bg-muted); font:inherit; font-size:var(--pulse-text-sm); text-align:left; cursor:pointer; }
.poll-options button:disabled { cursor:default; }
.poll-options button > span:first-child { display:flex; align-items:center; gap:9px; }
.poll-options button > span:first-child i { width:8px; height:8px; border:1px solid var(--ui-border); border-radius:50%; }
.poll-options button strong { flex:1; font-weight:600; }
.poll-options button em { color:var(--ui-text-highlighted); font-style:normal; font:600 13px Georgia,serif; }
.poll-options button.selected { border-color:var(--ui-primary); background:var(--ui-color-primary-50); }
.poll-options button.selected > span:first-child i { border-color:var(--ui-primary); background:var(--ui-primary); box-shadow:none; }
.poll-bar { height:2px; overflow:hidden; border-radius:2px; background:var(--ui-bg); }.poll-bar i { display:block; width:100%; height:100%; background:var(--ui-primary); transform:scaleX(var(--bar-scale, 0)); transform-origin:left; transition:transform .5s cubic-bezier(.2,.8,.2,1); animation:poll-bar-grow .5s cubic-bezier(.2,.8,.2,1) both; }
.poll-option--cyan .poll-bar i { background:var(--ui-bg); }.poll-option--gold .poll-bar i { background:var(--ui-bg); }
@keyframes poll-bar-grow { from { transform:scaleX(0); } to { transform:scaleX(var(--bar-scale, 0)); } }

.orbit-log {
  grid-area: orbit;
  display: grid;
  align-content: center;
  gap: 9px;
  padding: 24px;
  background:
    linear-gradient(155deg,var(--ui-bg-muted),var(--ui-bg) 50%);
}
.orbit-log > span { color:var(--ui-text-highlighted); font-size:var(--pulse-text-xs); letter-spacing:.14em; }
.orbit-log__line {height:5px;overflow:hidden;background:var(--ui-border);border-radius:5px;}
.orbit-log__line i {display:block;height:100%;background:var(--ui-primary);transform:scaleX(var(--bar-scale,0));transform-origin:left;}
.orbit-log strong { color:var(--ui-text-highlighted); font:600 22px var(--font-display); }.orbit-log p { margin:0; color:var(--ui-text-muted); font-size:var(--pulse-text-sm); }

.pulse-view-panel { max-width: 1480px; margin: clamp(24px,3vw,42px) auto; }
.pulse-view-enter-active { transition:opacity .28s ease, transform .32s cubic-bezier(.2,.8,.2,1); }
.pulse-view-leave-active { transition:opacity .14s ease, transform .14s ease; }
.pulse-view-enter-from { opacity:0; transform:translate3d(0,8px,0) scale(.992); }
.pulse-view-leave-to { opacity:0; transform:translate3d(0,-4px,0) scale(.996); }
.metric-shift-enter-active,.metric-shift-leave-active { transition:opacity .16s ease, transform .2s cubic-bezier(.2,.8,.2,1); }
.metric-shift-enter-from { opacity:0; transform:translate3d(0,5px,0) scale(.96); }
.metric-shift-leave-to { opacity:0; transform:translate3d(0,-4px,0) scale(.98); }
.signal-result-enter-active { transition:opacity .2s ease, transform .26s cubic-bezier(.2,.8,.2,1); }
.signal-result-leave-active { transition:opacity .13s ease, transform .13s ease; }
.signal-result-enter-from { opacity:0; transform:translate3d(0,7px,0) scale(.99); }
.signal-result-leave-to { opacity:0; transform:translate3d(0,-3px,0); }
.pulse-toast { position:fixed; z-index:40; right:24px; bottom:24px; display:flex; align-items:center; gap:9px; padding:13px 16px; border:1px solid var(--ui-border); border-radius:12px; color:var(--ui-text-highlighted); background:var(--ui-bg); box-shadow:none; font-size:var(--pulse-text-sm); }.pulse-toast span { color:var(--ui-text-highlighted); }
.pulse-toast-enter-active { transition:opacity .22s ease, transform .26s cubic-bezier(.2,.8,.2,1); }.pulse-toast-leave-active { transition:opacity .14s ease, transform .14s ease; }.pulse-toast-enter-from,.pulse-toast-leave-to { opacity:0; transform:translate3d(0,10px,0) scale(.98); }

.mode-card,
.poll-options button,
.answer-box button,
.primary-action,
.secondary-action { transition:border-color .18s ease, background-color .18s ease, color .18s ease, opacity .18s ease, transform .18s cubic-bezier(.2,.8,.2,1); }
.mode-card:hover,
.poll-options button:not(:disabled):hover,
.secondary-action:not(:disabled):hover { transform:translate3d(0,-1px,0); }
.mode-card:active,
.poll-options button:not(:disabled):active,
.answer-box button:active,
.primary-action:active,
.secondary-action:not(:disabled):active { transform:scale(.97); }
.pulse-tabs button:focus-visible,
.mode-card:focus-visible,
.poll-options button:focus-visible,
.answer-box button:focus-visible,
.primary-action:focus-visible,
.secondary-action:focus-visible { outline:2px solid var(--ui-primary); outline-offset:2px; }

.pulse-tabs .pulse-reset span {color:inherit;}
.signal-card--poll .signal-index {flex-wrap:wrap;gap:5px;}
.poll-options button > span:first-child i {flex:none; width:12px;height:12px;border-color:var(--ui-border-accented);}
.poll-options button:not(:disabled):hover {border-color:var(--ui-primary);}
@media(max-width:600px) {
  .pulse-tabs button {padding-inline:7px;gap:5px;font-size:13px;}
  .pulse-tabs button:not(.pulse-reset) svg {display:none;}
  .pulse-tabs .pulse-reset {margin-left:auto;}
  .star-stage :deep(.daily-planet) {width:min(85%,294px);}
}

@media (max-width: 1120px) {
  .observatory { grid-template-columns: 1fr 1fr; grid-template-areas:"star star" "question challenge" "poll poll" "orbit orbit"; }
  .star-stage { min-height:430px; }.signal-card--poll { grid-template-columns:100px minmax(220px,.8fr) 1.2fr; }
}

@media (min-width: 1121px) {
  .pulse-page {
    width: 100%;
    height: 100%;
    min-height: 0;
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    padding: 0 clamp(16px, 2.2vw, 32px) 8px;
    overflow: hidden;
  }

  .pulse-masthead {
    width: 100%;
    padding-top: 12px;
  }

  .pulse-tabs button {
    padding: 9px 15px;
  }

  .observatory {
    width: 100%;
    height: 100%;
    min-height: 0;
    grid-template-rows: minmax(0, 1fr) 132px;
    padding: 10px 0 8px;
    gap: 12px;
  }

  .signal-card {
    min-height: 0;
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: clamp(16px, 1.35vw, 22px);
  }

  .signal-index {
    margin-bottom: 12px;
  }

  .signal-heading h2,
  .poll-copy h2 {
    margin: 6px 0 8px;
    font-size: clamp(22px, 1.7vw, 29px);
  }

  .signal-heading p,
  .poll-copy p {
    font-size: 13px;
    line-height: 1.65;
  }

  .signal-tags {
    margin-top: 10px;
  }

  .question-stats {
    margin: 11px 0 7px;
  }

  .answer-box textarea {
    min-height: 76px;
    padding: 10px 12px;
  }

  .star-stage {
    height: auto;
    min-height: 0;
  }

  .star-stage :deep(.daily-planet) {
    width: min(36vh, 360px);
  }

  .star-stage__caption {
    top: 16px;
    left: 18px;
  }

  .star-stage__legend {
    bottom: 12px;
  }

  .mode-grid,
  .challenge-draw {
    margin-top: 12px;
  }

  .mode-card {
    padding: 11px 12px;
  }

  .challenge-code {
    padding: 12px 0 10px;
  }

  .challenge-facts {
    margin: 9px 0;
  }

  .signal-card--poll {
    grid-template-columns: 88px minmax(210px, .72fr) minmax(0, 1.5fr);
    gap: 16px;
    padding-block: 14px;
  }

  .poll-copy h2 {
    font-size: 22px;
  }

  .poll-copy p {
    display: none;
  }

  .poll-options {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 7px;
  }

  .poll-options button {
    align-content: center;
    min-height: 52px;
    padding: 8px 10px;
  }

  .orbit-log {
    gap: 6px;
    padding: 15px 18px;
  }

  .orbit-log strong {
    font-size: 20px;
  }

  .pulse-view-panel {
    width: 100%;
    height: calc(100% - 16px);
    min-height: 0;
    margin: 8px auto;
  }

}

@media (min-width: 1121px) and (max-height: 800px) {
  .pulse-masthead {
    padding-top: 8px;
  }

  .pulse-tabs button {
    padding-block: 8px;
  }

  .observatory {
    grid-template-rows: minmax(0, 1fr) 116px;
    padding-top: 8px;
  }

  .signal-card {
    padding: 18px;
  }

  .signal-index {
    margin-bottom: 8px;
  }

  .signal-heading h2 {
    font-size: 22px;
  }

  .signal-tags {
    margin-top: 7px;
  }

  .question-stats {
    margin-block: 7px;
  }

  .mode-grid {
    gap: 6px;
    margin-top: 8px;
  }

}

@media (max-width: 760px) {
  .pulse-page { padding-inline:10px; }.pulse-tabs { overflow-x:auto; }.pulse-tabs button { flex:0 0 auto; }.pulse-tabs .pulse-reset { margin-left:auto; }
  .observatory { grid-template-columns:1fr; grid-template-areas:"star" "question" "challenge" "poll" "orbit"; }
  .signal-card--poll { grid-template-columns:1fr; }.signal-card--poll .signal-index { margin-bottom:0; }.star-stage { min-height:370px; }.star-stage__legend { bottom:10px; }
}

@media (max-width: 480px) {
  .pulse-tabs button { padding:8px; }.pulse-tabs button span { display:none; }.pulse-reset { font-size:0 !important; }
  .signal-card { padding:20px 17px; border-radius:17px; }.star-stage { min-height:330px; }.star-stage__legend { gap:7px; }.challenge-actions { grid-template-columns:1fr; }.poll-copy h2 { font-size:22px; }
}

@media (prefers-reduced-motion: reduce) {
  .mode-card.choosing b::before,
  .poll-bar i {
    animation: none;
  }

  .pulse-tabs button:active,
  .mode-card:hover,
  .mode-card:active,
  .poll-options button:not(:disabled):hover,
  .poll-options button:not(:disabled):active,
  .answer-box button:active,
  .primary-action:active,
  .secondary-action:not(:disabled):hover,
  .secondary-action:not(:disabled):active {
    transform: none;
  }

  .pulse-view-enter-active,
  .pulse-view-leave-active,
  .metric-shift-enter-active,
  .metric-shift-leave-active,
  .signal-result-enter-active,
  .signal-result-leave-active,
  .pulse-toast-enter-active,
  .pulse-toast-leave-active {
    transition: opacity 0.14s linear;
  }

  .pulse-view-enter-from,
  .pulse-view-leave-to,
  .metric-shift-enter-from,
  .metric-shift-leave-to,
  .signal-result-enter-from,
  .signal-result-leave-to,
  .pulse-toast-enter-from,
  .pulse-toast-leave-to {
    transform: none;
  }
}
</style>
