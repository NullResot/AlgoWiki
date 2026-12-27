<template>
  <section class="rank-page">
    <header class="rank-hero">
      <div>
        <h1>贡献榜</h1>
        <p>感谢每一位参与 AlgoWiki 共建的伙伴。</p>
      </div>
      <div class="podium" aria-hidden="true">
        <svg viewBox="0 0 220 112" fill="none">
          <path d="M5 108H215M25 101H195" stroke="currentColor" opacity=".25"/>
          <g stroke="currentColor" stroke-linejoin="round">
            <path d="M32 100V69L58 62L84 69V100Z" fill="var(--ui-color-primary-50)"/>
            <path d="M136 100V80L162 73L188 80V100Z" fill="var(--ui-color-primary-50)"/>
            <path d="M32 69H84M136 80H188"/>
            <path d="M82 100V52L110 45L138 52V100Z" fill="var(--ui-color-primary-100)"/>
            <path d="M82 52H138"/>
            <path d="M54 27v12m-6-6h12m102 6v16m-8-8h16M144 14v8m-4-4h8" stroke-linecap="round" stroke-width="2"/>
          </g>
          <g text-anchor="middle" fill="currentColor" font-weight="700">
            <text x="58" y="91">2</text><text x="110" y="85" font-size="26">1</text><text x="162" y="96">3</text>
          </g>
        </svg>
        <Trophy :size="36" :stroke-width="1.7" />
      </div>
      <RouterLink v-if="auth.isAuthenticated" class="btn btn-accent" :to="{ name: 'profile-section', params: { section: 'invitation' } }">
        我的邀请
      </RouterLink>
    </header>

    <div class="rank-tabs-wrap">
      <nav class="rank-tabs" role="group" aria-label="贡献榜分类">
        <UButton variant="ghost" color="neutral"
          v-for="item in rankTabs"
          :key="item.key"
          type="button"
          :aria-pressed="activeType === item.key"
          :class="{ active: activeType === item.key }"
          @click="switchType(item.key)"
        >
          <component :is="item.icon" :size="17" />{{ item.label }}
        </UButton>
      </nav>
      <p class="rank-rule-hint"><Info :size="15" />{{ activeTab.ruleHint }}</p>
    </div>

    <SkeletonBlock
      v-if="loading && !rankResults.length"
      :lines="5"
      :line-height="18"
      label="正在加载贡献榜"
    />

    <EmptyErrorState
      v-else-if="loadError && !rankResults.length"
      tone="error"
      title="贡献榜加载失败"
      :description="loadError"
      action-label="重新加载"
      :busy="loading"
      @action="loadRankings"
    />

    <EmptyErrorState
      v-else-if="!loading && !rankResults.length"
      title="当前暂无贡献数据"
      description="随着大家参与条目编辑、Trick 投稿和社区共建，榜单会逐步充实。"
    />

    <ol v-else class="standings" :aria-label="activeTab.label + '榜'">
      <li v-for="(item, index) in rankResults" :key="rankKey(item, index)"
        :class="{ self: isCurrentUser(item), placed: index < 3 && displayScore(item) > 0 }">
        <span class="position tabular-nums">#{{ index + 1 }}</span>
        <img :src="item.avatar_url && !brokenAvatars.has(item.avatar_url) ? item.avatar_url : DEFAULT_AVATAR_URL"
          alt="" loading="lazy" @error="brokenAvatars.add(item.avatar_url)" />
        <div class="person">
          <strong :title="item.username">{{ item.username }}</strong>
          <small :title="item.school_name">{{ item.school_name || "未填写学校" }}</small>
        </div>
        <div class="score">
          <strong class="tabular-nums">{{ displayScore(item) }}</strong>
          <small>{{ activeTab.label.replace("贡献", "").trim() }}</small>
        </div>
        <UBadge v-if="isCurrentUser(item)" class="self-label" variant="solid" size="sm">我</UBadge>
      </li>
    </ol>
  </section>
</template>

<script setup>
import { Trophy, Braces, BookOpen, CalendarDays, Users, Info } from "@lucide/vue";
import { computed, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import EmptyErrorState from "../components/EmptyErrorState.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { useRequestControllers } from "../composables/useRequestControllers";
import api, { isRequestCanceled } from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { extractApiError } from "../utils/format";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const ui = useUiStore();
const requests = useRequestControllers();

const rankTabs = [
  {
    key: "trick",
    icon: Braces,
    label: "Trick 贡献",
    scoreKey: "trick_contribution_score",
    ruleHint: "通过审核的 Trick 投稿及社区认可表现。",
  },
  {
    key: "wiki",
    icon: BookOpen,
    label: "Wiki 贡献",
    scoreKey: "wiki_contribution_score",
    ruleHint: "算法百科条目创建与有效版本修订贡献。",
  },
  {
    key: "competition",
    icon: CalendarDays,
    label: "赛事贡献",
    scoreKey: "competition_contribution_score",
    ruleHint: "赛事日程补充、题解练兵反馈与竞赛资料协作。",
  },
  {
    key: "community",
    icon: Users,
    label: "社区贡献",
    scoreKey: "community_contribution_score",
    ruleHint: "有效好友邀请、日常讨论分享与社区互动活跃。",
  },
];

const validTypes = new Set(rankTabs.map((item) => item.key));
const activeType = ref(validTypes.has(String(route.query.type || "")) ? String(route.query.type) : "trick");
const rankResults = ref([]);
const loading = ref(false);
const loadError = ref("");
const DEFAULT_AVATAR_URL = "/wiki-assets/default-avatar.svg";

const activeTab = computed(() => rankTabs.find((item) => item.key === activeType.value) || rankTabs[0]);
const brokenAvatars = ref(new Set());

function isCurrentUser(item) {
  return Boolean(auth.user?.id && item?.id && Number(item.id) === Number(auth.user.id));
}

function displayScore(item) {
  return Number(item?.[activeTab.value.scoreKey] || 0);
}

function rankKey(item, index) {
  return item.id || `${activeType.value}-${index}`;
}

async function loadRankings() {
  const controller = requests.replace("rankings");
  loading.value = true;
  loadError.value = "";
  try {
    const { data } = await api.get("/contribution-rankings/", {
      params: { type: activeType.value, limit: 50 },
      signal: controller.signal,
    });
    if (!requests.isCurrent("rankings", controller)) return;
    rankResults.value = Array.isArray(data?.results) ? data.results : [];
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("rankings", controller)) return;
    const msg = extractApiError(error, "贡献榜加载失败，请稍后重试");
    loadError.value = msg;
    if (!rankResults.value.length) {
      ui.error(msg);
    }
  } finally {
    if (requests.release("rankings", controller)) {
      loading.value = false;
    }
  }
}

async function switchType(type) {
  if (!validTypes.has(type) || type === activeType.value) return;
  await router.replace({ name: "contributions", query: { type } });
}

watch(
  () => route.query.type,
  (raw) => {
    const nextType = validTypes.has(String(raw || "")) ? String(raw) : "trick";
    rankResults.value = [];
    activeType.value = nextType;
    loadRankings();
  },
  { immediate: true },
);
</script>

<style scoped>
.rank-page {
  width:min(1280px,100%);
  margin:auto;
  padding:32px 12px 64px;
}
.rank-hero {
  display:flex;
  align-items:center;
  gap:20px;
  padding-bottom:24px;
}
.rank-hero h1 {
  margin:0;
  font-size:clamp(30px,3vw,40px);
  line-height:1.2;
  letter-spacing:-.04em;
}
.rank-hero p {margin:12px 0 0;color:var(--ui-text-muted);}
.podium {position:relative;width:200px;margin-left:auto;color:var(--ui-primary-text);}
.podium svg:first-child {display:block;width:100%;}
.podium svg:last-child {position:absolute;top:4%;left:41%;width:18%;height:auto;fill:var(--ui-color-primary-100);}
.rank-tabs {
  display:flex;
  gap:26px;
  border-bottom:1px solid var(--ui-border);
}
.rank-tabs button {
  position:relative;
  justify-content:center;
  gap:8px;
  padding:14px 5px;
  font-size:15px;
  color:var(--ui-text-muted);
  border-radius:0;
  background:transparent;
}
.rank-tabs button:hover {color:var(--ui-text-highlighted);}
.rank-tabs button.active {color:var(--ui-primary-text);font-weight:600;}
.rank-tabs button.active::after {
  content:"";
  position:absolute;
  inset:auto 0 -1px;
  height:2px;
  background:var(--ui-primary);
}
.rank-rule-hint {
  display:flex;
  align-items:baseline;
  gap:8px;
  font-size:14px;
  color:var(--ui-text-muted);
  margin:18px 0 24px;
}
.rank-rule-hint svg {flex:none;align-self:flex-start;margin-top:3px;}
.standings {
  display:grid;
  grid-template-columns:repeat(4,minmax(0,1fr));
  gap:14px;
  padding:0;
  margin:0;
  list-style:none;
}
.standings li {
  position:relative;
  display:grid;
  grid-template-columns:auto 42px minmax(0,1fr) auto;
  gap:12px;
  align-items:center;
  padding:16px 14px;
  min-height:86px;
  border:1px solid var(--ui-border);
  background:var(--ui-bg);
  border-radius:var(--radius-xl);
}
.position {color:var(--ui-text-toned);font-size:14px;font-weight:600;}
.standings img {width:42px;height:42px;object-fit:cover;border-radius:50%;}
.person,.score {display:grid;gap:4px;min-width:0;}
.person strong,.person small {white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.person strong {font-size:15px;font-weight:600;}
.standings small {font-size:13px;color:var(--ui-text-muted);}
.score {text-align:right;max-width:10ch;}
.score strong {font-size:21px;line-height:1.15;color:var(--ui-primary-text);overflow-wrap:anywhere;}
.placed:nth-child(1) {background:#fffbef;border-color:#f6cd79;}
.placed:nth-child(1) .position {color:#a65b05;}
.placed:nth-child(2) {border-color:#abbcd0;}
.placed:nth-child(3) {border-color:#dfbca6;}
.standings li.self {box-shadow:inset 0 0 0 1px var(--ui-primary);}
.self-label {position:absolute;top:-9px;right:10px;}
@media(max-width:1160px) {
  .standings {grid-template-columns:repeat(3,minmax(0,1fr));}
}
@media(max-width:880px) {
  .standings {grid-template-columns:repeat(2,minmax(0,1fr));}
}
@media(max-width:720px) {
  .rank-page {padding:20px 0 40px;}
  .rank-hero {gap:8px;flex-wrap:wrap;}
  .rank-hero p {font-size:13px;}
  .podium {width:clamp(72px,23vw,130px);}
  .rank-tabs {display:grid;grid-template-columns:repeat(4,1fr);gap:2px;}
  .rank-tabs button {padding:12px 0;gap:5px;flex-direction:column;font-size:13px;}
  .rank-rule-hint {font-size:13px;margin:16px 0;}
}
@media(max-width:590px) {
  .standings {gap:10px;}
  .standings li {grid-template-columns:32px minmax(0,1fr);gap:9px 8px;padding:12px;}
  .standings img {width:32px;height:32px;grid-row:2;}
  .position {grid-row:1;}
  .person {grid-column:2;grid-row:2;gap:1px;}
  .person strong {font-size:14px;}
  .score {grid-column:2;grid-row:1;display:flex;align-items:baseline;justify-content:end;gap:4px;max-width:none;flex-wrap:wrap;}
  .score strong {font-size:17px;}
  .standings small {font-size:11px;}
}
@media(max-width:365px){.podium {display:none;}.score small {display:none;}}
</style>
