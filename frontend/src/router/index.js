import { createRouter, createWebHistory } from "vue-router";

import HomePage from "../pages/HomePage.vue";
import api from "../services/api";
import { useAuthStore } from "../stores/auth";
import { resolveSafeRedirect } from "../utils/format";
import { safeScrollBehavior } from "../utils/motion";

const AnnouncementsPage = () => import("../pages/AnnouncementsPage.vue");
const CompetitionZonePage = () => import("../pages/CompetitionZonePage.vue");
const SearchPage = () => import("../pages/SearchPage.vue");
const WikiPage = () => import("../pages/WikiPage.vue");
const ArticlePage = () => import("../pages/ArticlePage.vue");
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

const ROUTE_CHUNK_RELOAD_QUERY = "__route_reload__";
const ROUTE_CHUNK_ERROR_PATTERN =
  /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module|Unable to preload CSS/i;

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
];

// A skeleton may be shorter than the previous reading position.
let cancelRestore;
function restorePosition(saved) {
  const target = { ...saved, behavior: "instant" };
  const fits = () => document.documentElement.scrollHeight >= saved.top + window.innerHeight;
  if (!saved.top || fits() || typeof ResizeObserver === "undefined") return target;

  return new Promise((resolve) => {
    const inputs = ["wheel", "touchstart", "pointerdown", "keydown"];
    const observer = new ResizeObserver(() => {
      if (fits()) finish(target);
    });
    const cancel = () => finish(false);
    const timer = window.setTimeout(() => finish(target), 1800);
    function finish(position) {
      observer.disconnect();
      window.clearTimeout(timer);
      for (const event of inputs) window.removeEventListener(event, cancel, true);
      cancelRestore = undefined;
      resolve(position);
    }
    cancelRestore = cancel;
    for (const event of inputs) {
      window.addEventListener(event, cancel, { capture: true, passive: true });
    }
    observer.observe(document.body);
  });
}

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) {
      return restorePosition(savedPosition);
    }
    if (to.name === "competitions" && to.query.trick !== from.query.trick && !to.hash) {
      return { top: 0, behavior: "instant" };
    }
    if (to.hash) {
      return {
        el: to.hash,
        top: 88,
        behavior: to.path === from.path ? safeScrollBehavior("smooth") : "instant",
      };
    }
    if (to.path === from.path && to.name === from.name) {
      return false;
    }
    return { top: 0, behavior: "instant" };
  },
});

router.onError((error) => {
  const message = String(error?.message || "");
  if (typeof window === "undefined" || !ROUTE_CHUNK_ERROR_PATTERN.test(message)) {
    return;
  }

  const currentUrl = new URL(window.location.href);
  if (currentUrl.searchParams.get(ROUTE_CHUNK_RELOAD_QUERY) === "1") {
    return;
  }

  currentUrl.searchParams.set(ROUTE_CHUNK_RELOAD_QUERY, "1");
  window.location.replace(currentUrl.toString());
});

router.beforeEach(async (to) => {
  cancelRestore?.();
  const auth = useAuthStore();

  if (
    to.name === "competitions" &&
    String(to.query.tab || "").trim() === "qa"
  ) {
    return { name: "competitions", query: { tab: "calendar" } };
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
  const isInitialNavigation = !from.name;
  if (!isInitialNavigation && to.fullPath === from.fullPath) {
    return;
  }
  const safePath = String(to.path || "/").split(/[?#]/, 1)[0] || "/";
  api.post("/site-visits/track/", {
    path: safePath,
  }).catch(() => {});
});

router.isReady().then(() => {
  if (typeof window === "undefined") {
    return;
  }

  const currentUrl = new URL(window.location.href);
  if (currentUrl.searchParams.get(ROUTE_CHUNK_RELOAD_QUERY) !== "1") {
    return;
  }

  currentUrl.searchParams.delete(ROUTE_CHUNK_RELOAD_QUERY);
  window.history.replaceState({}, document.title, `${currentUrl.pathname}${currentUrl.search}${currentUrl.hash}`);
});

export default router;
