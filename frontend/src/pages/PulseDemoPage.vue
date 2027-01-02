<template>
  <section class="pulse-page">
    <div class="pulse-noise" aria-hidden="true"></div>
    <header class="pulse-masthead">
      <h1 class="sr-only">社区今日话题</h1>
      <nav class="pulse-tabs" aria-label="今日话题与星图">
        <button v-for="item in tabs" :key="item.id" :class="{ active: activeTab === item.id }" @click="switchTab(item.id)">
          <span>{{ item.index }}</span>{{ item.label }}
        </button>
        <button class="pulse-reset" aria-label="刷新今日共读、讨论与投票" type="button" :disabled="pulse.loading" @click="refreshPulse">↻ 刷新</button>
      </nav>
      <Transition name="signal-result">
        <div v-if="pulse.error" class="pulse-error" role="alert">
          <span>{{ pulse.error.retryable ? "SIGNAL DELAY" : "SIGNAL NOTICE" }}</span>
          <p>{{ pulse.error.message }}</p>
          <button v-if="pulse.error.retryable" type="button" @click="refreshPulse">重新连接</button>
          <button type="button" class="pulse-error__close" aria-label="关闭信号提示" @click="pulse.error = null">×</button>
        </div>
      </Transition>
    </header>

    <Transition name="pulse-view" mode="out-in">
      <section v-if="activeTab === 'observatory'" key="observatory" class="observatory" aria-label="今日话题">
        <section class="star-stage" aria-label="今日参与情况" style="--signal-order: 0">
          <header class="daily-checkin">
            <div>
              <strong>今日参与 {{ pulse.progressCount }} / 3</strong>
              <p>{{ pulse.state.signed ? "签到已记入星图" : "北京时间零点更新" }}</p>
            </div>
            <RouterLink v-if="!pulse.isAuthenticated" class="checkin-button" :to="{ name: 'auth', query: { redirect: '/pulse' } }">登录后签到</RouterLink>
            <button v-else type="button" class="checkin-button" :disabled="pulse.state.signed || Boolean(pulse.activeAction) || pulse.loading" @click="signInToday">
              {{ pulse.state.signed ? "今日已签到" : pulse.activeAction === "check-in" ? "签到中…" : "今日签到" }}
            </button>
          </header>
          <DailyPlanet
            :business-date="pulse.state.edition?.date || shanghaiTodayKey"
            :progress="pulse.progressCount"
          />
          <div class="star-stage__legend">
            <span :class="{ active: pulse.state.communityCompleted }"><i class="gold"></i>讨论</span>
            <span :class="{ active: pulse.state.signed }"><i class="cyan"></i>签到</span>
            <span :class="{ active: pulse.state.pollCompleted }"><i class="violet"></i>投票</span>
          </div>
        </section>

        <article class="signal-card signal-card--question" :class="{ complete: pulse.state.communityCompleted }" style="--signal-order: 0">
          <div class="signal-index"><span>01</span><i></i><small>{{ pulse.state.communityCompleted ? "SIGNAL LOCKED" : "OPEN SIGNAL" }}</small></div>
          <div class="signal-heading">
            <span>00:00 · 今日讨论</span>
            <h2>{{ dailyQuestion.title }}</h2>
            <p>{{ dailyQuestion.content_md }}</p>
          </div>
          <div class="signal-tags"><span># 算法竞赛</span><span># 今日观点</span><span># 多回答</span></div>
          <div class="question-stats">
            <RouterLink v-if="pulse.state.edition?.date" :to="{ name: 'pulse-discussion-detail', params: { date: pulse.state.edition.date } }">
              查看讨论（{{ dailyQuestion.answer_count || dailyQuestion.answers?.length || 0 }}）
            </RouterLink>
            <span>问题长期开放</span>
          </div>

          <div v-if="!pulse.isAuthenticated" class="auth-signal">
            <span>登录后可分享自己的观点和经历。</span>
            <RouterLink :to="{ name: 'auth', query: { redirect: route.fullPath } }">登录并回答</RouterLink>
          </div>
          <div v-else class="answer-box">
            <textarea
              v-model="answerDraft"
              rows="3"
              maxlength="1800"
              placeholder="写下一条判断规则、一个反例，或一次真实的比赛取舍……（Ctrl/Cmd + Enter 发送）"
              @keydown.ctrl.enter.prevent="submitAnswer"
              @keydown.meta.enter.prevent="submitAnswer"
            ></textarea>
            <div>
              <small>{{ answerDraft.length }}/1800 · {{ pulse.state.communityCompleted ? "可以继续补充新的回答" : "通过审核后会公开展示" }}</small>
              <button type="button" :disabled="pulse.activeAction === 'answer'" @click="submitAnswer">{{ pulse.activeAction === "answer" ? "发送中" : "发布回答" }}</button>
            </div>
          </div>
          <div v-if="dailyQuestion.answers?.length" class="answer-preview">
            <article v-for="answer in dailyQuestion.answers.slice(0, 2)" :key="answer.id">
              <strong>{{ answer.author.username }}</strong><p>{{ answer.content_md }}</p>
            </article>
          </div>
        </article>

        <article class="signal-card signal-card--reading" style="--signal-order: 2">
          <div class="signal-index"><span>02</span><i></i><small>DAILY READING</small></div>
          <div class="signal-heading">
            <span>今日共读</span>
            <h2>{{ reading.title }}</h2>
            <p>从这个主题里挑一篇感兴趣的文章。发现遗漏时，可以在正文页提交修订。</p>
          </div>
          <div class="reading-actions">
            <RouterLink :to="reading.to">阅读 Wiki <span aria-hidden="true">→</span></RouterLink>
            <RouterLink :to="{ name: 'pulse-discussions' }">往期讨论 <span aria-hidden="true">→</span></RouterLink>
          </div>
          <details v-if="outstanding.length" class="legacy-records">
            <summary>核对之前领取的记录</summary>
            <div v-for="record in outstanding" :key="record.id">
              <span>{{ record.business_date }} · 截至 {{ deadlineLabel(record.deadline_at) }}</span>
              <button type="button" :disabled="Boolean(pulse.activeAction)" @click="settle(record.id)">核对已有提交</button>
            </div>
          </details>
        </article>

        <article class="signal-card signal-card--poll" :class="{ complete: pulse.state.pollCompleted }" style="--signal-order: 3">
          <div class="signal-index"><span>03</span><i></i><small>{{ pulse.state.pollCompleted ? "OPINION RECORDED" : "OPEN VOTE" }}</small></div>
          <div class="poll-copy"><span>00:00 · 今日投票</span><h2>{{ dailyPoll.prompt }}</h2><p>{{ pulse.isAuthenticated ? "选择更符合你看法的选项，投票后查看结果。" : "登录后参与投票并查看结果。" }}</p></div>
          <div class="poll-options">
            <button
              v-for="option in pulse.pollResults"
              :key="option.id"
              type="button"
              :class="[`poll-option--${option.tone}`, { selected: dailyPoll.selected_option_id === option.id }]"
              :disabled="pulse.state.pollCompleted || Boolean(pulse.activeAction)"
              @click="vote(option.id)"
            >
              <span><i></i><strong>{{ option.label }}</strong><em v-if="pulse.state.pollCompleted">{{ option.percent }}%</em></span>
              <span v-if="pulse.state.pollCompleted" class="poll-bar"><i :style="{ '--bar-scale': option.percent / 100 }"></i></span>
            </button>
          </div>
        </article>

        <aside class="orbit-log" style="--signal-order: 4">
          <span>PERSONAL ORBIT / TODAY</span>
          <div class="orbit-log__line"><i :style="{ '--bar-scale': pulse.progressCount / 3 }"></i></div>
          <strong>{{ pulse.isComplete ? "今日星图已写入" : `还差 ${3 - pulse.progressCount} 束信号` }}</strong>
          <p>{{ pulse.isComplete ? "明天零点将更新讨论、共读和投票。" : "签到、讨论和投票都可以单独参与。" }}</p>
        </aside>
      </section>

      <PulseAtlasPanel
        v-else-if="activeTab === 'atlas'"
        key="atlas"
        :progress="pulse.progressCount"
        :atlas="pulse.atlas"
        :wallet="pulse.state.wallet"
        :pending-makeups="pendingMakeups"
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
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { useSectionNav } from "../composables/useSectionNav";

import PulseAtlasPanel from "../components/pulse-demo/PulseAtlasPanel.vue";
import DailyPlanet from "../components/pulse-demo/DailyPlanet.vue";
import PulseRankingPanel from "../components/pulse-demo/PulseRankingPanel.vue";
import { getRatingBand, getShanghaiDateKey } from "../features/pulse/pulseState";
import { useAuthStore } from "../stores/auth";
import { usePulseStore } from "../stores/pulse";
import { useUiStore } from "../stores/ui";

const route = useRoute();
const router = useRouter();
const pulse = usePulseStore();
const auth = useAuthStore();
const ui = useUiStore();
const activeTab = ref("observatory");
const answerDraft = ref("");
const rankingLoading = ref(false);
const rankingError = ref("");
const toastMessage = ref("");
let toastTimer = null;
const authSessionKey = computed(() => auth.token || "anonymous");
const shanghaiTodayKey = computed(() => getShanghaiDateKey());

const tabs = [
  { id: "observatory", index: "01", label: "今日话题" },
  { id: "atlas", index: "02", label: "我的星图" },
  { id: "ranking", index: "03", label: "脉冲排行" },
];

const dailyQuestion = computed(() => pulse.state.edition?.question || { title: "正在接收今日话题", content_md: "请稍候。", answers: [] });
const dailyPoll = computed(() => pulse.state.edition?.poll || { prompt: "正在接收今日投票", options: [] });
const { sectionNav } = useSectionNav();
const reading = computed(() => {
  const date = pulse.state.edition?.date || getShanghaiDateKey();
  const options = sectionNav.value.filter(row => row.slug && row.label);
  const index = options.length ? Math.floor(Date.parse(date + "T00:00:00Z") / 86400000) % options.length : 0;
  const topic = options[index];
  return {
    title: topic ? topic.label.replace(/^\s*\d+[.．、]\s*/, "") : "竞赛 Wiki",
    to: topic ? { name: "wiki", query: { category: topic.slug } } : { name: "wiki" },
  };
});

const now = ref(Date.now());
const outstanding = computed(() => [pulse.state.challenge, pulse.state.previousChallenge].filter(
  record => record?.status === "assigned" && Date.parse(record.deadline_at) > now.value,
));
const pendingMakeups = computed(() => pulse.state.pendingMakeups.filter(
  row => row?.assignment?.id && Date.parse(row.assignment.deadline_at) > now.value,
));
function deadlineLabel(value) {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Shanghai",
  }).format(new Date(value));
}
let clock;
onMounted(() => {
  pulse.initialize(authSessionKey.value).catch(() => {});
  clock = window.setInterval(() => { now.value = Date.now(); }, 30000);
});
watch(authSessionKey, async (key, previous) => {
  if (key === previous) return;
  answerDraft.value = "";
  await pulse.initialize(key).catch(() => {});
});
onBeforeUnmount(() => {
  window.clearTimeout(toastTimer);
  window.clearInterval(clock);
});

function notify(message) {
  toastMessage.value = message;
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => (toastMessage.value = ""), 2600);
}

async function run(action, successMessage) {
  try {
    await action();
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
  if (!answerDraft.value.trim()) return notify("先写下你的思路再发布。");
  if (pulse.activeAction) return;
  const draft = answerDraft.value;
  const sent = await run(async () => {
    const response = await pulse.answerQuestion(draft);
    notify(response?.status === "visible"
      ? "回答已公开，可在每日讨论中查看。"
      : response?.status === "hidden"
        ? "回答未通过审核，请查看站内通知。"
        : "回答已保存，审核通过后公开。");
  });
  if (sent && answerDraft.value === draft) answerDraft.value = "";
}

async function signInToday() {
  if (!pulse.isAuthenticated || pulse.state.signed || pulse.activeAction) return;
  await run(() => pulse.checkIn(), "已记录今日签到");
}

async function settle(id) {
  await run(() => pulse.checkAssignment(id), "原记录已核对");
}

async function createMakeup(targetDate, kind) {
  if (!pulse.isAuthenticated) {
    await router.push({ name: "auth", query: { redirect: "/pulse" } });
    return;
  }
  const isSuper = kind === "super";
  const confirmed = await ui.confirm({
    title: isSuper ? "使用超级补签卡" : "使用普通补签卡",
    message: isSuper
      ? `将为 ${targetDate} 消耗 1 张超级补签卡，恢复签到并增加 1 分。`
      : `将为 ${targetDate} 消耗 1 张普通补签卡，仅恢复签到，不增加积分。`,
    confirmText: "确认补签",
    cancelText: "取消",
    danger: true,
  });
  if (!confirmed) return;
  const created = await run(() => pulse.createMakeup(targetDate, kind), "已恢复签到记录");
  if (created) await pulse.loadAtlas().catch(() => {});
}

async function checkMakeup(assignmentId) {
  const completed = await run(() => pulse.checkAssignment(assignmentId), "历史补签记录已核对");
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
  if (!pulse.isAuthenticated) {
    await router.push({ name: "auth", query: { redirect: route.fullPath } });
    return;
  }
  await run(() => pulse.vote(optionId), "投票成功，可以查看大家的选择。");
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
    if (!band) return notify("只有保留分数记录的账号可查看分段榜");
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
  min-height: calc(100vh - var(--topbar-height, 64px));
  padding: 0 clamp(14px, 3vw, 46px) 40px;
  overflow: hidden;
  color: #d8dce4;
  background:
    radial-gradient(circle at 50% 32%, rgba(54, 75, 110, 0.16), transparent 36%),
    radial-gradient(circle at 8% 55%, rgba(104, 66, 137, 0.08), transparent 28%),
    #090d17;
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
.pulse-tabs { display: flex; min-height: 52px; align-items: center; gap: 5px; padding: 5px; border-top: 1px solid rgba(255,255,255,.07); border-bottom: 1px solid rgba(255,255,255,.07); }
.pulse-tabs button { display: inline-flex; min-height: 40px; align-items: center; gap: 10px; border: 0; padding: 11px 16px; border-radius: 9px; color: #778297; background: transparent; font: inherit; font-size: var(--pulse-text-md); cursor: pointer; transition: color .18s ease, background-color .18s ease, transform .18s cubic-bezier(.2,.8,.2,1); }
.pulse-tabs button span { color: #465164; font: 700 var(--pulse-text-xs) Georgia,serif; }
.pulse-tabs button.active { color: #eee9df; background: rgba(255,255,255,.055); }
.pulse-tabs button.active span { color: var(--pulse-gold); }
.pulse-tabs .pulse-reset { margin-left: auto; color: #6e798b; }
.pulse-tabs button:hover { color:#f0ede6; background:rgba(255,255,255,.045); }
.pulse-tabs button:active { transform:scale(.97); }
.pulse-tabs button:disabled { opacity:.45; cursor:wait; }
.pulse-error { position:absolute; z-index:8; right:0; bottom:-48px; display:flex; align-items:center; gap:10px; max-width:min(560px,90vw); padding:9px 11px; border:1px solid rgba(244,170,92,.28); border-radius:10px; color:#d9dee7; background:rgba(18,23,36,.97); box-shadow:0 14px 34px rgba(0,0,0,.26); }
.pulse-error span { color:#e6b45d; font-size:var(--pulse-text-xs); letter-spacing:.13em; white-space:nowrap; }.pulse-error p { margin:0; color:#9aa5b7; font-size:var(--pulse-text-sm); }.pulse-error button { min-height:36px; border:0; border-radius:7px; padding:6px 10px; color:#171b25; background:#e2b45d; font-size:var(--pulse-text-xs); font-weight:800; cursor:pointer; }
.pulse-error .pulse-error__close { width:28px; min-height:28px; padding:0; color:#9aa5b7; background:rgba(255,255,255,.06); font-size:16px; line-height:1; }
.pulse-error .pulse-error__close:hover { color:#eef2f7; background:rgba(255,255,255,.14); }

.observatory { max-width: 1480px; margin: 0 auto; padding: clamp(24px, 3vw, 42px) 0; display: grid; grid-template-columns: minmax(280px, 1fr) minmax(330px, .92fr) minmax(300px, 1fr); grid-template-areas: "question star reading" "poll poll orbit"; gap: clamp(14px, 1.5vw, 22px); align-items: stretch; }
.observatory > .signal-card,
.observatory > .star-stage,
.observatory > .orbit-log { animation:signal-arrive .34s cubic-bezier(.2,.8,.2,1) both; animation-delay:calc(var(--signal-order, 0) * 45ms); }
.signal-card, .orbit-log { position: relative; overflow: hidden; border: 1px solid rgba(255,255,255,.075); border-radius: 20px; background: linear-gradient(145deg, rgba(19,24,38,.92), rgba(10,14,25,.92)); box-shadow: 0 24px 70px rgba(0,0,0,.12); }
.signal-card { padding: clamp(20px, 2.2vw, 30px); }
.signal-card::after { content:""; position:absolute; inset:0; pointer-events:none; opacity:0; background:linear-gradient(120deg,rgba(95,216,167,.07),transparent 50%); transition: opacity .3s; }
.signal-card.complete::after { opacity:1; }
.signal-card,
.orbit-log {
  border: 1px solid transparent;
  box-shadow:
    0 26px 74px rgba(0, 0, 0, 0.2),
    inset 0 1px 0 rgba(255, 255, 255, 0.035);
}
.signal-card--question {
  grid-area: question;
  background:
    linear-gradient(145deg, rgba(10, 31, 32, 0.94), rgba(9, 15, 26, 0.95)) padding-box,
    linear-gradient(135deg, rgba(92, 174, 156, 0.28), rgba(93, 153, 184, 0.08), rgba(200, 167, 92, 0.12)) border-box;
}
.signal-card--reading {
  scroll-margin-top: 82px;
  grid-area: reading;
  background:
    linear-gradient(145deg, rgba(12, 23, 39, 0.96), rgba(24, 17, 43, 0.94)) padding-box,
    linear-gradient(135deg, rgba(90, 153, 184, 0.26), rgba(137, 102, 181, 0.22), rgba(200, 167, 92, 0.1)) border-box;
}
.signal-card--poll {
  grid-area: poll;
  display: grid;
  grid-template-columns: 130px minmax(230px, .72fr) minmax(360px, 1.28fr);
  gap: 24px;
  align-items: center;
  background:
    linear-gradient(105deg, rgba(11, 31, 31, 0.95), rgba(15, 24, 40, 0.95), rgba(30, 20, 48, 0.94)) padding-box,
    linear-gradient(90deg, rgba(92, 174, 156, 0.28), rgba(90, 153, 184, 0.22), rgba(137, 102, 181, 0.24)) border-box;
}
.signal-index { display: flex; align-items: center; gap: 9px; margin-bottom: 21px; }
.signal-index > span { color: #4f5a6c; font: 700 13px Georgia,serif; }
.signal-index i { width: 24px; height: 1px; background: #374153; }
.signal-index small { color: #6c788b; font-size: var(--pulse-text-xs); letter-spacing: .13em; }
.complete .signal-index small { color: #64cda2; }
.signal-heading > span, .poll-copy > span { color: var(--pulse-gold); font-size: var(--pulse-text-xs); letter-spacing: .14em; }
.signal-heading h2, .poll-copy h2 { margin: 9px 0 12px; color: #efede7; font: 600 clamp(21px,2.1vw,30px)/1.22 Georgia,"Songti SC",serif; }
.signal-heading p, .poll-copy p { margin: 0; color: #929daf; font-size: 13px; line-height: 1.72; text-wrap: pretty; }
.signal-tags { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 16px; }
.signal-tags span { padding: 6px 9px; border-radius: 999px; color: #8490a4; background: rgba(255,255,255,.035); font-size: var(--pulse-text-xs); }
.question-stats { display: flex; gap: 14px; margin: 19px 0 9px; color: #718096; font-size: var(--pulse-text-xs); }
.answer-box { overflow: hidden; border: 1px solid rgba(255,255,255,.08); border-radius: 13px; background: rgba(0,0,0,.13); }
.answer-box textarea { width: 100%; resize: none; border: 0; outline: 0; padding: 13px; color: #dce0e6; background: transparent; font: inherit; font-size: 13px; line-height: 1.7; }
.answer-box textarea::placeholder { color: #505b6e; }
.answer-box > div { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 8px 8px 8px 12px; border-top: 1px solid rgba(255,255,255,.06); }
.answer-box small { color: #6d798d; font-size: var(--pulse-text-xs); }
.answer-box button, .primary-action { min-height: 40px; border: 0; border-radius: 8px; padding: 9px 13px; color: #171b25; background: var(--pulse-gold); font: inherit; font-size: var(--pulse-text-sm); font-weight: 800; cursor: pointer; }
.answer-box button:disabled,.primary-action:disabled { opacity:.45; cursor:wait; }
.answer-preview { display:grid; gap:6px; margin-top:8px; }
.answer-preview article { min-width:0; padding:8px 10px; border-left:2px solid rgba(226,180,93,.34); border-radius:0 8px 8px 0; background:rgba(255,255,255,.018); }
.answer-preview strong { color:#b7c0ce; font-size:var(--pulse-text-xs); }.answer-preview p { overflow:hidden; margin:4px 0 0; color:#808ca0; font-size:var(--pulse-text-xs); line-height:1.6; white-space:nowrap; text-overflow:ellipsis; }
.auth-signal { display:flex; align-items:center; justify-content:space-between; gap:14px; margin-top:18px; padding:14px; border:1px solid rgba(226,180,93,.16); border-radius:12px; color:#909caf; background:rgba(226,180,93,.035); font-size:var(--pulse-text-sm); line-height:1.65; }
.auth-signal a { flex:0 0 auto; padding:8px 10px; border-radius:8px; color:#181d28; background:#e2b45d; text-decoration:none; font-weight:800; }
.answer-complete { margin-top: 18px; padding: 15px; border: 1px solid rgba(94,206,159,.18); border-radius: 13px; background: rgba(94,206,159,.055); }
.answer-complete span { color: #69d5a9; font-size: var(--pulse-text-sm); font-weight: 750; }
.answer-complete p { margin: 10px 0; color: #cbd2d8; font-size: 13px; line-height: 1.7; }
.answer-complete small { color: #718095; font-size: var(--pulse-text-xs); }

.star-stage {
  grid-area: star;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  place-items: center;
  min-width: 0;
  overflow: hidden;
  padding: 16px 18px;
  border: 1px solid rgba(255,255,255,.09);
  border-radius: 20px;
  background: radial-gradient(circle,rgba(65,79,111,.16),transparent 74%), #0c121f;
}
.star-stage__legend { display: flex; justify-content: center; flex-wrap: wrap; gap: 12px; }
.star-stage__legend span { display: flex; align-items: center; gap: 5px; color: #a9b5c8; font-size: var(--pulse-text-xs); }
.star-stage__legend span.active { color:#c9d0d9; }
.star-stage__legend i { width:5px; height:5px; border-radius:50%; background:#455065; }
.star-stage__legend .gold { background:#dfae54; }.star-stage__legend .cyan { background:#50c7f3; }.star-stage__legend .violet { background:#987bf3; }

.reading-actions { display:grid; margin-top:18px; gap:8px; }
.reading-actions a { color:#b9e9f6; display:flex; justify-content:space-between; padding:11px 14px; background:rgba(111,214,238,.06); border:1px solid rgba(145,203,227,.18); border-radius:9px; font-size:15px; font-weight:600; text-decoration:none; }
.reading-actions a:hover { background:rgba(111,214,238,.14); }
.daily-checkin { width: 100%; display: flex; justify-content: space-between; gap: 8px; align-items: center; z-index: 1; }
.daily-checkin strong { color: #f5f1e6; font-size: 16px; font-weight: 700; }
.daily-checkin p { font-size: 13px; line-height: 1.5; margin: 4px 0 0; color: #b0c3d4; }
.checkin-button {
  display: inline-flex; align-items: center; justify-content: center; min-height: 44px; padding: 10px 15px;
  border: none; border-radius: 9px; font-size: 15px; font-weight: 700; background: #95e2da; color: #0a322e;
  cursor: pointer; text-decoration: none; white-space: nowrap;
}
.checkin-button:focus-visible { outline: 3px solid #ffe3a5; outline-offset: 3px; }
.checkin-button:disabled { background: #1e4b49; color: #c2efee; cursor: default; }
.legacy-records { margin-top:15px; font-size:14px; color:#adcbdf; }
.legacy-records summary { cursor:pointer; }
.legacy-records div { display:flex; flex-wrap:wrap; gap:10px; padding:10px 0; }
.legacy-records button { background:transparent; color:#b9e9f6; border:1px solid #547987; border-radius:8px; padding:8px; cursor:pointer; }

.signal-card--poll .signal-index { margin:0; }
.poll-copy h2 { font-size:25px; }
.poll-options { display:grid; gap:8px; }
.poll-options button { display:grid; min-height:44px; gap:7px; width:100%; padding:11px 13px; border:1px solid rgba(255,255,255,.075); border-radius:10px; color:#cfd4dc; background:rgba(255,255,255,.02); font:inherit; font-size:var(--pulse-text-sm); text-align:left; cursor:pointer; }
.poll-options button:disabled { cursor:default; }
.poll-options button > span:first-child { display:flex; align-items:center; gap:9px; }
.poll-options button > span:first-child i { width:8px; height:8px; border:1px solid #596577; border-radius:50%; }
.poll-options button strong { flex:1; font-weight:600; }
.poll-options button em { color:#d7dce3; font-style:normal; font:600 13px Georgia,serif; }
.poll-options button.selected { border-color:rgba(159,134,255,.4); background:rgba(159,134,255,.07); }
.poll-options button.selected > span:first-child i { border-color:#a68eff; background:#a68eff; box-shadow:0 0 9px rgba(166,142,255,.65); }
.poll-bar { height:2px; overflow:hidden; border-radius:2px; background:rgba(255,255,255,.05); }.poll-bar i { display:block; width:100%; height:100%; background:#9c82f5; transform:scaleX(var(--bar-scale, 0)); transform-origin:left; transition:transform .5s cubic-bezier(.2,.8,.2,1); animation:poll-bar-grow .5s cubic-bezier(.2,.8,.2,1) both; }
.poll-option--cyan .poll-bar i { background:#59c8ef; }.poll-option--gold .poll-bar i { background:#dcb05b; }
@keyframes poll-bar-grow { from { transform:scaleX(0); } to { transform:scaleX(var(--bar-scale, 0)); } }

.orbit-log {
  grid-area: orbit;
  display: grid;
  align-content: center;
  gap: 9px;
  padding: 24px;
  background:
    linear-gradient(145deg, rgba(9, 29, 30, 0.95), rgba(25, 18, 42, 0.94)) padding-box,
    linear-gradient(90deg, rgba(200, 167, 92, 0.22), rgba(92, 174, 156, 0.16), rgba(137, 102, 181, 0.25)) border-box;
}
.orbit-log > span { color:#6f7b90; font-size:var(--pulse-text-xs); letter-spacing:.14em; }
.orbit-log__line { height:2px; overflow:hidden; background:rgba(255,255,255,.06); }.orbit-log__line i { display:block; width:100%; height:100%; background:linear-gradient(90deg,#e2b45d,#62ceef,#9f86ff); box-shadow:0 0 9px rgba(98,206,239,.5); transform:scaleX(var(--bar-scale, 0)); transform-origin:left; transition:transform .45s cubic-bezier(.2,.8,.2,1); }
.orbit-log strong { color:#e8e7e2; font:600 22px Georgia,serif; }.orbit-log p { margin:0; color:#7f8b9f; font-size:var(--pulse-text-sm); }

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
.pulse-toast { position:fixed; z-index:40; right:24px; bottom:24px; display:flex; align-items:center; gap:9px; padding:13px 16px; border:1px solid rgba(226,180,93,.3); border-radius:12px; color:#ebe7dc; background:rgba(18,23,35,.96); box-shadow:0 18px 45px rgba(0,0,0,.35); font-size:var(--pulse-text-sm); }.pulse-toast span { color:#e2b45d; }
.pulse-toast-enter-active { transition:opacity .22s ease, transform .26s cubic-bezier(.2,.8,.2,1); }.pulse-toast-leave-active { transition:opacity .14s ease, transform .14s ease; }.pulse-toast-enter-from,.pulse-toast-leave-to { opacity:0; transform:translate3d(0,10px,0) scale(.98); }

.mode-card,
.poll-options button,
.answer-box button,
.primary-action,
.secondary-action { transition:border-color .18s ease, background-color .18s ease, color .18s ease, opacity .18s ease, transform .18s cubic-bezier(.2,.8,.2,1); }
.poll-options button:not(:disabled):hover,
.secondary-action:not(:disabled):hover { transform:translate3d(0,-1px,0); }
.poll-options button:not(:disabled):active,
.answer-box button:active,
.primary-action:active,
.secondary-action:not(:disabled):active { transform:scale(.97); }
.pulse-tabs button:focus-visible,
.mode-card:focus-visible,
.poll-options button:focus-visible,
.answer-box button:focus-visible,
.primary-action:focus-visible,
.secondary-action:focus-visible { outline:2px solid rgba(92,205,244,.7); outline-offset:2px; }

@keyframes signal-arrive {
  from { opacity:0; transform:translate3d(0,8px,0) scale(.992); }
  to { opacity:1; transform:translate3d(0,0,0) scale(1); }
}

@media (max-width: 1120px) {
  .observatory { grid-template-columns: 1fr 1fr; grid-template-areas:"star star" "question reading" "poll poll" "orbit orbit"; }
  .star-stage {
    grid-template-columns: 96px minmax(0, 1fr); grid-template-rows: auto auto;
    padding: 8px 18px 8px 8px; gap: 2px 16px;
  }
  .star-stage :deep(.daily-planet) { grid-column: 1; grid-row: 1 / 3; width: 100%; }
  .daily-checkin { grid-column: 2; align-self: end; }
  .star-stage__legend { grid-column: 2; justify-self: start; align-self: center; }
  .signal-card--poll { grid-template-columns:100px minmax(220px,.8fr) 1.2fr; }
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
    width: min(34vh, 92%, 360px);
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


}

@media (max-width: 760px) {
  .pulse-page { padding-inline:10px; }.pulse-tabs { overflow-x:auto; }.pulse-tabs button { flex:0 0 auto; }.pulse-tabs .pulse-reset { margin-left:0; }
  .observatory { grid-template-columns:minmax(0, 1fr); grid-template-areas:"star" "question" "reading" "poll" "orbit"; padding-top: 12px; }
  .signal-card--poll { grid-template-columns:1fr; }.signal-card--poll .signal-index { margin-bottom:0; }
}

@media (max-width: 480px) {
  .star-stage { grid-template-columns: clamp(62px, 20vw, 82px) minmax(0, 1fr); padding: 12px 14px 12px 4px; gap: 6px 8px; }
  .daily-checkin strong { font-size: 14px; }
  .daily-checkin p { font-size: 12px; margin-top: 2px; }
  .checkin-button { padding-inline: 10px; font-size: 14px; }
  .pulse-tabs button { padding:10px; }.pulse-tabs button span { display:none; }.pulse-reset { font-size:0 !important; }.pulse-reset::after { content:"↺"; font-size:13px; }
  .signal-card { padding:20px 17px; border-radius:17px; }.poll-copy h2 { font-size:22px; }
}

@media (max-width: 355px) {
  .pulse-tabs { gap: 2px; }
  .pulse-tabs button { padding-inline: 7px; font-size: 14px; }
  .star-stage { grid-template-columns: 58px minmax(0, 1fr); padding-right: 10px; }
  .checkin-button { padding-inline: 7px; }
}
@media (prefers-reduced-motion: reduce) {
  .observatory > .signal-card,
  .observatory > .star-stage,
  .observatory > .orbit-log,
  .poll-bar i {
    animation: none;
  }

  .pulse-tabs button:active,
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
.question-stats a { color: var(--pulse-gold); text-decoration: underline; text-underline-offset: 3px; }
</style>
