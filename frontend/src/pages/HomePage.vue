<template>
  <section class="home-redesign">
    <div class="home-inner">
      <KnowledgeDesk />
      <div class="home-updates">
        <section class="site-news" id="announcement-feed">
          <header>
            <h2>站内公告</h2>
            <RouterLink :to="{ name: 'announcements' }">查看全部</RouterLink>
          </header>
          <SkeletonBlock v-if="loading" :lines="2" :line-height="18" label="正在加载公告" />
          <EmptyErrorState
            v-else-if="failure" tone="error" title="暂时无法获取公告"
            action-label="重新加载" @action="retryNews"
          />
          <ul v-else-if="news.length">
            <li v-for="row in news" :key="row.id">
              <RouterLink :to="{ name: 'announcements', query: { announcement: String(row.id) } }">
                <span v-if="row.level === 'emergency' || row.level === 'important'" class="news-label">{{ row.level === "emergency" ? "紧急" : "重要" }}</span>
                <strong>{{ row.title }}</strong>
                <time :datetime="row.created_at">{{ formatDate(row.created_at) }}</time>
              </RouterLink>
            </li>
          </ul>
          <p v-else class="meta">暂时没有新公告</p>
        </section>
        <section class="more">
          <h2>认识 AlgoWiki</h2>
          <nav aria-label="项目和社区">
            <RouterLink :to="{ name: 'school-surveys' }">高校校队调研</RouterLink>
            <RouterLink :to="{ name: 'contributions' }">贡献榜</RouterLink>
            <RouterLink to="/extra/about">使用文档</RouterLink>
            <RouterLink to="/profile/feedback">问题反馈</RouterLink>
          </nav>
        </section>
      </div>
      <a class="replay-banner" href="/replay/" target="_blank" rel="noopener noreferrer">
        <img src="/replay/trophy.svg" alt="" width="38" height="38" />
        <span class="replay-label">
          <strong>2026 年度回顾</strong>
          <span>Codeforces · AtCoder</span>
        </span>
        <span class="replay-cta">查看回顾 <span aria-hidden="true">↗</span></span>
      </a>

      <details class="team-disclosure" @toggle="showTeam = $event.target.open">
        <summary>项目维护者{{ auth.isManager ? "与成员信息管理" : "" }}</summary>
        <SiteTeam v-if="showTeam" />
      </details>
    </div>
  </section>
</template>

<script setup lang="ts">
import { defineAsyncComponent, inject, onMounted, ref, shallowRef } from "vue";
import { RouterLink } from "vue-router";
import EmptyErrorState from "../components/EmptyErrorState.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import KnowledgeDesk from "../components/KnowledgeDesk.vue";
import { formatDate } from "../utils/format";
import { useAuthStore } from "../stores/auth";
import { readAnnouncements } from "../services/announcementReader";
import { retryNoticesKey } from "../composables/useAnnouncementPopup";

const SiteTeam = defineAsyncComponent(() => import("../components/SiteTeam.vue"));
const auth = useAuthStore();
const showTeam = ref(false);
const news = shallowRef<Array<{ id: number; title: string; created_at: string; level: string }>>([]);
const loading = ref(true);
const failure = ref(false);
const retryNotices = inject<() => Promise<void>>(retryNoticesKey);

function retryNews() {
  void retryNotices?.();
  void loadNews();
}

async function loadNews() {
  failure.value = false;
  loading.value = true;
  try {
    const { news: items } = await readAnnouncements(auth, true);
    news.value = Array.isArray(items) ? items.slice(0, 3) : [];
  } catch {
    failure.value = true;
  } finally {
    loading.value = false;
  }
}

onMounted(loadNews);
</script>

<style scoped>
.home-redesign {
  position: relative;
  isolation: isolate;
  width: 100%;
  overflow: hidden;
  overflow: clip;
  background: var(--surface-page);
}

:global(html[data-theme="midnight"] .home-redesign) {
  background:
    radial-gradient(circle at 82% 16%, rgba(137, 102, 181, 0.1), transparent 31%),
    radial-gradient(circle at 24% 42%, rgba(92, 174, 156, 0.08), transparent 34%),
    linear-gradient(145deg, #03070b 0%, #071116 46%, #0b0c17 100%);
}

:global(html[data-theme="midnight"] .home-redesign::before) {
  content: "";
  position: absolute;
  z-index: 0;
  top: clamp(-250px, -13vw, -110px);
  left: clamp(-420px, -18vw, -170px);
  width: min(76vw, 1080px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: url("../assets/pulse/planet-obsidian.webp") center / 120% no-repeat;
  -webkit-mask-image: radial-gradient(
    circle at 50% 50%,
    black 0 58%,
    rgba(0, 0, 0, 0.78) 68%,
    transparent 82%
  );
  mask-image: radial-gradient(
    circle at 50% 50%,
    black 0 58%,
    rgba(0, 0, 0, 0.78) 68%,
    transparent 82%
  );
  opacity: 0.52;
  filter: saturate(0.78) contrast(1.08);
  pointer-events: none;
}

:global(html[data-theme="midnight"] .home-redesign::after) {
  content: "";
  position: absolute;
  z-index: 1;
  inset: 0;
  background:
    radial-gradient(circle at 8% 17%, rgba(238, 236, 229, 0.66) 0 1px, transparent 1.5px),
    radial-gradient(circle at 70% 12%, rgba(200, 167, 92, 0.55) 0 1px, transparent 1.6px),
    radial-gradient(circle at 89% 37%, rgba(126, 187, 188, 0.46) 0 1px, transparent 1.7px),
    radial-gradient(circle at 36% 68%, rgba(238, 236, 229, 0.42) 0 0.8px, transparent 1.4px),
    radial-gradient(circle at 58% 84%, rgba(90, 153, 184, 0.4) 0 0.8px, transparent 1.5px);
  background-size: 360px 320px, 520px 430px, 410px 370px, 620px 480px, 470px 390px;
  opacity: 0.62;
  pointer-events: none;
}

.replay-banner {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 16px;
  width: 100%;
  min-height: 85px;
  padding: 14px clamp(16px, 2vw, 26px);
  text-align: left;
  color: white;
  border-radius: 16px;
  border: 1px solid #637dee;
  background: linear-gradient(90deg, #070e39 5%, #081846eb 22%, #0b195835 65%, #060c3499 100%),
    url("/replay/rooftop.webp") right 88% / cover no-repeat;
  box-shadow: 0 7px 18px #0a206823;
  text-decoration: none;
}
.replay-banner img { image-rendering: pixelated; }
.replay-label { display: grid; gap: 3px; color: #fff; line-height: 1.35; }
.replay-label strong { font-size: 21px; font-weight: 750; letter-spacing: .02em; }
.replay-label > span { font-size: 13px; color: #c8d9ff; }
.replay-cta {
  margin-left: auto;
  color: #211b36;
  background: #ffdc68;
  padding: 9px 14px;
  border-radius: 7px;
  box-shadow: 0 3px #d88b20;
  font-size: 14px;
  font-weight: 700;
  white-space: nowrap;
}
.replay-banner:hover .replay-cta { background: #fff1a8; }
.replay-banner:focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; }
@media (max-width: 540px) {
  .replay-banner { gap: 10px; padding: 12px; min-height: 84px; margin: 0; }
  .replay-banner img { width: 26px; height: 26px; }
  .replay-label strong { font-size: clamp(14px, 4.25vw, 19px); }
  .replay-label > span { font-size: 11px; }
  .replay-cta { padding: 8px; font-size: 12px; }
}
@media (max-width: 370px) {
  .replay-banner img { display: none; }
}


.home-inner {
  position: relative;
  z-index: 2;
  width: min(100%, 1312px);
  margin: 0 auto;
  padding: clamp(18px, 2vw, 30px) clamp(15px, 3vw, 44px) 36px;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 20px;
}
.home-updates {
  display: grid;
  grid-template-columns: minmax(0, 1.56fr) minmax(340px, 1fr);
  gap: 20px;
}
.site-news, .more {
  padding: 20px 24px;
  border: 1px solid var(--panel-border);
  border-radius: var(--radius-md);
  background: var(--surface);
}
.site-news header, .site-news li a {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.home-updates h2 { font-size: 18px; }
.home-updates a, .team-disclosure summary { font-size: 14px; color: var(--text-soft); }
.home-updates header a, .home-updates a:hover, .team-disclosure summary:hover { color: var(--accent); }
.site-news ul { margin: 9px 0 0; padding: 0; list-style: none; }
.site-news li + li { border-top: 1px solid var(--hairline); }
.site-news li a { padding: 9px 0; }
.site-news li strong { flex: 1; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.site-news time { font-size: 13px; color: var(--muted); font-variant-numeric: tabular-nums; }
.news-label { color: var(--danger); font-size: 13px; }
.more nav { display: flex; flex-wrap: wrap; gap: 14px 20px; margin-top: 18px; }
.team-disclosure { padding: 0 6px; }
.team-disclosure summary { cursor: pointer; width: fit-content; }
@media (max-width: 830px) {
  .home-inner, .home-updates { gap: 14px; }
  .home-updates { grid-template-columns: minmax(0, 1fr); }
  .site-news, .more { padding: 16px; }
}
@media (max-width: 540px) {
  .home-inner { padding: 14px 12px 36px; }
  .replay-label { min-width: 0; }
  .replay-label strong { font-size: 15px; }
}
</style>
