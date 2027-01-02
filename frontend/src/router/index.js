import { shallowRef } from "vue";
import { createRouter, createWebHistory } from "vue-router";

import HomePage from "../pages/HomePage.vue";
import api from "../services/api";
import { useAuthStore } from "../stores/auth";
import { resolveSafeRedirect } from "../utils/format";
import { competitionLabel } from "../utils/training";
import { safeScrollBehavior } from "../utils/motion";
import { prepareAssetRecovery } from "../utils/assetRecovery";

const AnnouncementsPage = () => import("../pages/AnnouncementsPage.vue");
const CompetitionZonePage = () => import("../pages/CompetitionZonePage.vue");
const SearchPage = () => import("../pages/SearchPage.vue");
const WikiPage = () => import("../pages/WikiPage.vue");
const ArticlePage = () => import("../pages/ArticlePage.vue");
const GuestBookmarksPage = () => import("../pages/GuestBookmarksPage.vue");
const SchoolSurveyPage = () => import("../pages/SchoolSurveyPage.vue");
const ContributionRankPage = () => import("../pages/ContributionRankPage.vue");
const ProfilePage = () => import("../pages/ProfilePage.vue");
const ExtraPage = () => import("../pages/ExtraPage.vue");
const AdminPage = () => import("../pages/AdminPage.vue");
const AuthPage = () => import("../pages/AuthPage.vue");
const MomentsPage = () => import("../pages/MomentsPage.vue");
const PulseDiscussionsPage = () => import("../pages/PulseDiscussionsPage.vue");
const PulseDiscussionDetailPage = () => import("../pages/PulseDiscussionDetailPage.vue");
const ReviewPage = () => import("../pages/ReviewPage.vue");
const RevisionReviewPage = () => import("../pages/RevisionReviewPage.vue");
const PulseDemoPage = () => import("../pages/PulseDemoPage.vue");

const manageSections = [
  { path: "users", name: "manage-users", section: "users" },
  {
    path: "competition-wiki",
    name: "manage-competition-wiki",
    section: "competition-wiki",
  },
  {
    path: "competition-zone",
    name: "manage-competition-zone",
    section: "competition-zone",
  },
  {
    path: "document-pages",
    name: "manage-document-pages",
    section: "document-pages",
  },
  {
    path: "announcements",
    name: "manage-announcements",
    section: "announcements",
  },
  {
    path: "image-gallery",
    name: "manage-image-gallery",
    section: "image-gallery",
  },
  {
    path: "moments",
    name: "manage-moments",
    section: "moments",
  },
  {
    path: "deleted-content",
    name: "manage-deleted-content",
    section: "deleted-content",
  },
  { path: "assistant", name: "manage-assistant", section: "assistant" },
  {
    path: "ai-moderation",
    name: "manage-ai-moderation",
    section: "ai-moderation",
  },
  { path: "captcha", name: "manage-captcha", section: "captcha" },
  { path: "invitations", name: "manage-invitations", section: "invitations" },
  { path: "pulse", name: "manage-pulse", section: "pulse" },
  { path: "site-visits", name: "manage-site-visits", section: "site-visits", requiresSuperAdmin: true },
  { path: "events", name: "manage-events", section: "events" },
  { path: "security", name: "manage-security", section: "security" },
];

const reviewSections = [
  { path: "/review", name: "review", section: "revisions" },
  { path: "/review/practice", name: "review-practice", section: "practice" },
  { path: "/review/notices", name: "review-notices", section: "notices" },
  { path: "/review/schedules", name: "review-schedules", section: "schedules" },
  { path: "/review/tickets", name: "review-tickets", section: "tickets" },
  { path: "/review/comments", name: "review-comments", section: "comments" },
  { path: "/review/moments", name: "review-moments", section: "moments" },
  {
    path: "/review/moment-comments",
    name: "review-moment-comments",
    section: "moment_comments",
  },
  {
    path: "/review/moment-reports",
    name: "review-moment-reports",
    section: "moment_reports",
  },
  { path: "/review/tricks", name: "review-tricks", section: "tricks" },
  {
    path: "/review/trick-terms",
    name: "review-trick-terms",
    section: "trick_terms",
  },
].filter((item) => item.section !== "trick_terms");

const routes = [
  { path: "/", name: "home", component: HomePage },
  {
    // Retired warm-up URLs lead to the corresponding public reading chapter.
    path: "/training/:level(start|basics)",
    redirect: to => ({ name: "wiki", query: { level: to.params.level } }),
  },
  {
    path: "/pulse",
    name: "pulse",
    component: PulseDemoPage,
  },
  {
    path: "/pulse-demo",
    redirect: { name: "pulse" },
  },
  {
    path: "/announcements",
    name: "announcements",
    component: AnnouncementsPage,
  },
  // Archived moderation notices did not include a submission ID.
  { path: "/competition", redirect: "/profile/learning" },
  {
    path: "/competition-calendar",
    name: "competition-calendar",
    redirect: { name: "competitions", query: { tab: "calendar" } },
  },
  {
    path: "/competitions",
    name: "competitions",
    component: CompetitionZonePage,
  },
  {
    path: "/school-surveys",
    name: "school-surveys",
    component: SchoolSurveyPage,
  },
  {
    path: "/contributions",
    name: "contributions",
    component: ContributionRankPage,
  },
  {
    path: "/search",
    name: "search",
    component: SearchPage,
  },
  {
    path: "/friendly-links",
    name: "friendly-links",
    redirect: {
      name: "extra",
      params: { slug: "about" },
      query: { doc: "friendly-links" },
    },
  },
  { path: "/wiki", name: "wiki", component: WikiPage },
  { path: "/bookmarks", name: "bookmarks", component: GuestBookmarksPage },
  { path: "/wiki/:id", name: "article", component: ArticlePage, props: true },
  { path: "/questions", redirect: { name: "home" } },
  {
    path: "/moments",
    name: "moments",
    component: MomentsPage,
    meta: { requiresAuth: true },
  },
  {
    path: "/moments/discussions",
    name: "pulse-discussions",
    component: PulseDiscussionsPage,
  },
  {
    path: "/moments/discussions/:date",
    name: "pulse-discussion-detail",
    component: PulseDiscussionDetailPage,
    props: true,
  },
  {
    path: "/profile",
    name: "profile",
    component: ProfilePage,
    meta: { requiresAuth: true },
  },
  {
    path: "/profile/:section",
    name: "profile-section",
    component: ProfilePage,
    meta: { requiresAuth: true },
  },
  {
    path: "/extra/tricks",
    name: "extra-tricks",
    redirect: { name: "competitions", query: { tab: "tricks" } },
  },
  { path: "/extra/:slug", name: "extra", component: ExtraPage, props: true },
  {
    path: "/manage",
    name: "admin",
    component: AdminPage,
    props: { section: "users" },
    meta: { requiresManager: true },
  },
  ...manageSections.map((item) => ({
    path: `/manage/${item.path}`,
    name: item.name,
    component: AdminPage,
    props: { section: item.section },
    meta: {
      requiresManager: true,
      ...(item.requiresSuperAdmin ? { requiresSuperAdmin: true } : {}),
    },
  })),
  {
    path: "/manage/:legacySection",
    redirect: (to) => {
      const match = manageSections.find(
        (item) => item.section === to.params.legacySection,
      );
      return match ? { name: match.name } : { name: "admin" };
    },
    meta: { requiresManager: true },
  },
  ...reviewSections.map((item) => ({
    path: item.path,
    name: item.name,
    component: ReviewPage,
    props: { section: item.section },
    meta: { requiresManager: true },
  })),
  {
    path: "/review/trick-terms",
    redirect: { name: "review-tricks" },
    meta: { requiresManager: true },
  },
  {
    path: "/review/questions",
    redirect: { name: "review" },
    meta: { requiresManager: true },
  },
  {
    path: "/review/answers",
    redirect: { name: "review" },
    meta: { requiresManager: true },
  },
  {
    path: "/review/submissions",
    redirect: { name: "review-tickets" },
  },
  {
    path: "/review/revisions/:id",
    name: "review-revision",
    component: RevisionReviewPage,
    props: true,
    meta: { requiresManager: true },
  },
  { path: "/auth", name: "auth", component: AuthPage },
  { path: "/:pathMatch(.*)*", name: "not-found", component: () => import("../pages/NotFoundPage.vue") },
];

export const assetWarning = shallowRef(null);
const installRecovery = typeof window === "undefined" ? null : prepareAssetRecovery(window, (issue) => {
  assetWarning.value = issue;
});

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) {
      return savedPosition;
    }
    if (to.hash) {
      return {
        el: to.hash,
        top: 88,
        behavior: safeScrollBehavior("smooth"),
      };
    }
    if (to.name === "competitions" && from.query.tab !== to.query.tab) return { top: 0 };
    if (to.path === from.path && to.name === from.name) {
      return false;
    }
    return { top: 0 };
  },
});

router.beforeEach(async (to) => {
  const auth = useAuthStore();

  if (
    to.name === "competitions" &&
    String(to.query.tab || "").trim() === "qa"
  ) {
    return { name: "competitions", query: { tab: "calendar" } };
  }

  if (to.name === "pulse" && to.query.focus === "challenge") {
    const query = { ...to.query };
    delete query.focus;
    return { name: "pulse", query, hash: to.hash, replace: true };
  }

  const requiresProtected = Boolean(
    to.meta.requiresAuth || to.meta.requiresManager || to.meta.requiresSuperAdmin,
  );

  if (auth.token && (!auth.user || (!auth.sessionVerified && requiresProtected))) {
    try {
      await auth.verifySession();
    } catch {
      auth.clearAuth();
    }
  } else if (auth.token && !auth.sessionVerified) {
    auth.verifySession().catch(() => {
      auth.clearAuth();
    });
  }

  if (to.name === "bookmarks" && auth.isAuthenticated) {
    return { name: "profile-section", params: { section: "stars" }, replace: true };
  }

  if (to.name === "profile-section" && to.params.section === "stars" && !auth.isAuthenticated) {
    return { name: "bookmarks", replace: true };
  }

  if (requiresProtected && !auth.isAuthenticated) {
    const safeRedirect = resolveSafeRedirect(to.fullPath);
    return {
      name: "auth",
      query: safeRedirect ? { redirect: safeRedirect } : undefined,
    };
  }

  if (to.meta.requiresSuperAdmin && !auth.isSuperAdmin) {
    return { name: "home" };
  }

  if (to.meta.requiresManager && !auth.isManager) {
    return { name: "home" };
  }

  return true;
});

router.afterEach((to, from, failure) => {
  if (failure || typeof window === "undefined") {
    return;
  }
  const titles = {
    home: "算法竞赛知识库", bookmarks: "本机收藏",
    pulse: "今日话题", announcements: "站内公告",
    competitions: competitionLabel, "school-surveys": "高校校队调研", contributions: "贡献榜",
    search: "站内搜索", wiki: "竞赛 Wiki", article: "竞赛 Wiki", moments: "社区动态",
    "pulse-discussions": "每日讨论", "pulse-discussion-detail": "每日讨论",
    profile: "个人中心", "profile-section": "个人中心", extra: "文档", auth: "账号登录",
    "not-found": "页面不存在",
  };
  const title = titles[to.name] || (to.meta.requiresManager ? "管理与审核" : "算法竞赛知识库");
  const isInitialNavigation = !from.name;
  // Server previews belong to the requested document, not the next SPA route.
  const initialTitle = isInitialNavigation && document.querySelector('meta[data-aw-head][property="og:title"]')?.content;
  if (!isInitialNavigation && to.fullPath.split("#")[0] !== from.fullPath.split("#")[0]) {
    document.querySelectorAll("[data-aw-head]").forEach(node => node.remove());
  }
  if (isInitialNavigation || to.fullPath.split("#")[0] !== from.fullPath.split("#")[0]) {
    document.title = initialTitle || title + " · AlgoWiki";
  }
  // Vue Router resolves the first component asynchronously. It should be
  // readable as soon as it is available, even on a slow first visit.
  to.meta.animateRoute = !isInitialNavigation;
  if (!isInitialNavigation && to.path === from.path &&
      (!from.query.tab || to.query.tab === from.query.tab) &&
      (!from.query.article || to.query.article === from.query.article) &&
      (!from.query.doc || to.query.doc === from.query.doc)) {
    return;
  }
  const safePath = String(to.path || "/").split(/[?#]/, 1)[0] || "/";
  api.post("/site-visits/track/", {
    path: safePath,
  }).catch(() => {});
});

// Register after access checks so a retry never skips an authentication redirect.
installRecovery?.(router);

export default router;
