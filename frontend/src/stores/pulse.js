import { computed, onScopeDispose, ref } from "vue";
import { defineStore } from "pinia";

import {
  createEmptyPulseState,
  getBindingCountdown,
  getPulseError,
  normalizePulsePayload,
  shouldRefreshPulseDate,
  shouldRefreshPulseSession,
} from "../features/pulse/pulseState";
import pulseApi from "../services/pulse";

const FIRST_VISIT_PREFIX = "algowiki-pulse-visited";

function idempotencyKey(prefix) {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${prefix}:${crypto.randomUUID()}`;
  }
  return `${prefix}:${Date.now()}:${Math.random().toString(16).slice(2)}`;
}

function millisecondsUntilShanghaiMidnight() {
  const now = new Date();
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Shanghai",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]));
  const nextUtc = Date.UTC(Number(values.year), Number(values.month) - 1, Number(values.day) + 1, -8);
  return Math.max(1000, nextUtc - now.getTime());
}

export const usePulseStore = defineStore("pulse", () => {
  const state = ref(createEmptyPulseState());
  const initialized = ref(false);
  const loading = ref(false);
  const activeAction = ref("");
  const error = ref(null);
  const firstVisitSeen = ref(true);
  const rankings = ref([]);
  const rankingPage = ref({ count: 0, page: 1, page_size: 20, total_pages: 1 });
  const atlas = ref({ current: 0, longest: 0, signed_dates: [] });
  const nowTick = ref(Date.now());
  let tickTimer = null;
  let midnightTimer = null;
  let loadedSessionKey = "";
  let initializePromise = null;
  let pendingInitializeKey = "";
  let rankingRequestId = 0;
  let atlasRequestId = 0;
  let todayRequestId = 0;
  let sessionVersion = 0;

  const progressCount = computed(() => state.value.progress);
  const isComplete = computed(() => progressCount.value === 3);
  const isAuthenticated = computed(() => state.value.isAuthenticated);
  const showFirstVisit = computed(
    () => initialized.value && Boolean(state.value.edition) && !firstVisitSeen.value,
  );
  const bindingCountdown = computed(() =>
    getBindingCountdown(state.value.pendingVerification, nowTick.value),
  );
  const currentChallenge = computed(() => state.value.challenge);
  const canReroll = computed(
    () =>
      Boolean(state.value.challenge) &&
      state.value.challenge.status === "assigned" &&
      Number(state.value.challenge.rerolls_remaining || 0) > 0 &&
      state.value.wallet.reroll > 0,
  );
  const pollResults = computed(() =>
    (state.value.edition?.poll?.options || []).map((option, index) => ({
      ...option,
      label: option.text,
      percent: Number(option.percentage || 0),
      tone: ["violet", "cyan", "gold", "mint", "rose"][index % 5],
    })),
  );

  function syncFirstVisit() {
    const date = state.value.edition?.date;
    if (!date || typeof window === "undefined") {
      firstVisitSeen.value = true;
      return;
    }
    try {
      firstVisitSeen.value = window.localStorage.getItem(`${FIRST_VISIT_PREFIX}:${date}`) === "1";
    } catch {
      firstVisitSeen.value = true;
    }
  }

  function syncTickTimer() {
    if (typeof window === "undefined") return;
    window.clearInterval(tickTimer);
    tickTimer = null;
    if (!state.value.pendingVerification?.expires_at) return;
    tickTimer = window.setInterval(() => {
      if (!state.value.pendingVerification?.expires_at) {
        window.clearInterval(tickTimer);
        tickTimer = null;
        return;
      }
      nowTick.value = Date.now();
    }, 1000);
  }

  function startTimers() {
    if (typeof window === "undefined") return;
    syncTickTimer();
    window.clearTimeout(midnightTimer);
    midnightTimer = window.setTimeout(async () => {
      await fetchToday().catch(() => {});
      startTimers();
    }, millisecondsUntilShanghaiMidnight() + 250);
  }

  async function handleVisibilityChange() {
    if (document.visibilityState !== "visible") return;
    if (!shouldRefreshPulseDate(state.value.edition?.date)) return;
    await fetchToday().catch(() => {});
    startTimers();
  }

  function bindVisibilityRefresh() {
    if (typeof document === "undefined") return;
    document.removeEventListener("visibilitychange", handleVisibilityChange);
    document.addEventListener("visibilitychange", handleVisibilityChange);
  }

  async function fetchToday() {
    const requestId = ++todayRequestId;
    loading.value = true;
    error.value = null;
    try {
      const payload = await pulseApi.today();
      if (requestId !== todayRequestId) return state.value;
      state.value = normalizePulsePayload(payload);
      syncFirstVisit();
      syncTickTimer();
      return state.value;
    } catch (requestError) {
      if (requestId !== todayRequestId) return state.value;
      error.value = getPulseError(requestError);
      throw requestError;
    } finally {
      if (requestId === todayRequestId) loading.value = false;
    }
  }

  async function initialize(sessionKey = "anonymous") {
    const normalizedKey = String(sessionKey || "").trim() || "anonymous";
    if (initializePromise && pendingInitializeKey === normalizedKey) return initializePromise;
    if ((pendingInitializeKey || loadedSessionKey) !== normalizedKey) {
      sessionVersion += 1;
      rankingRequestId += 1;
      atlasRequestId += 1;
      state.value = createEmptyPulseState();
      atlas.value = { current: 0, longest: 0, signed_dates: [] };
      rankings.value = [];
      rankingPage.value = { count: 0, page: 1, page_size: 20, total_pages: 1 };
      initialized.value = false;
      activeAction.value = "";
    }
    if (
      !shouldRefreshPulseSession({
        initialized: initialized.value,
        loadedSessionKey,
        nextSessionKey: normalizedKey,
      })
    ) {
      return state.value;
    }
    const version = sessionVersion;
    pendingInitializeKey = normalizedKey;
    const currentPromise = (async () => {
      try {
        await fetchToday();
        if (version === sessionVersion && pendingInitializeKey === normalizedKey) {
          initialized.value = true;
          loadedSessionKey = normalizedKey;
          startTimers();
          bindVisibilityRefresh();
        }
        return state.value;
      } finally {
        if (initializePromise === currentPromise) {
          initializePromise = null;
          pendingInitializeKey = "";
        }
      }
    })();
    initializePromise = currentPromise;
    return currentPromise;
  }

  async function runAction(name, callback, { refresh = true } = {}) {
    const version = sessionVersion;
    activeAction.value = name;
    error.value = null;
    try {
      const result = await callback();
      // A successful write must not be repeated if only the follow-up read failed.
      if (refresh && version === sessionVersion) {
        await fetchToday().catch(() => {
          if (version === sessionVersion) {
            error.value = { message: "操作已完成，最新进度暂时无法读取。请刷新查看。", retryable: true };
          }
        });
      }
      return result;
    } catch (requestError) {
      if (version !== sessionVersion) throw requestError;
      error.value = getPulseError(requestError);
      if (error.value.refreshRequired) {
        await fetchToday().catch(() => {});
      }
      throw requestError;
    } finally {
      if (version === sessionVersion && activeAction.value === name) activeAction.value = "";
    }
  }

  const answerQuestion = (content) => runAction("answer", () => pulseApi.answer(content));
  const vote = (optionId) => runAction("vote", () => pulseApi.vote(optionId));
  const startBinding = (handle) => runAction("bind-start", () => pulseApi.startBinding(handle));
  const verifyBinding = () => {
    const verificationId = state.value.pendingVerification?.id;
    if (!verificationId) return Promise.reject(new Error("没有待验证的绑定请求"));
    return runAction("bind-verify", () => pulseApi.verifyBinding(verificationId));
  };
  const selfUnbind = (password) => runAction("unbind", () => pulseApi.selfUnbind(password));
  const chooseChallenge = (mode) => runAction("choose", () => pulseApi.chooseChallenge(mode));
  const rerollChallenge = () => runAction("reroll", () => pulseApi.rerollChallenge());
  const checkChallenge = () => {
    const assignmentId = state.value.challenge?.id;
    if (!assignmentId) return Promise.reject(new Error("没有可检测的挑战"));
    return runAction("check", () => pulseApi.checkChallenge(assignmentId));
  };
  const checkAssignment = (assignmentId) => {
    if (!assignmentId) return Promise.reject(new Error("没有可检测的补签挑战"));
    return runAction("check-makeup", () => pulseApi.checkChallenge(assignmentId));
  };
  const createMakeup = (targetDate, kind) =>
    runAction("makeup", () => pulseApi.createMakeup(targetDate, kind));
  const redeem = (code) =>
    runAction("redeem", () => pulseApi.redeem(code, idempotencyKey("pulse-redeem")));

  async function loadAtlas() {
    const requestId = ++atlasRequestId;
    const payload = await pulseApi.atlas();
    if (requestId === atlasRequestId) atlas.value = payload;
    return atlas.value;
  }

  async function loadRankings(params = {}) {
    const requestId = ++rankingRequestId;
    const data = await pulseApi.rankings(params);
    if (requestId !== rankingRequestId) return rankings.value;
    rankings.value = data.results || [];
    rankingPage.value = {
      count: Number(data.count || 0),
      page: Number(data.page || 1),
      page_size: Number(data.page_size || params.page_size || 20),
      total_pages: Math.max(1, Number(data.total_pages || 1)),
    };
    return rankings.value;
  }

  function dismissFirstVisit() {
    const date = state.value.edition?.date;
    firstVisitSeen.value = true;
    if (date && typeof window !== "undefined") {
      try { window.localStorage.setItem(`${FIRST_VISIT_PREFIX}:${date}`, "1"); } catch { /* Session only */ }
    }
  }

  onScopeDispose(() => {
    if (typeof window === "undefined") return;
    window.clearInterval(tickTimer);
    window.clearTimeout(midnightTimer);
    document.removeEventListener("visibilitychange", handleVisibilityChange);
  });

  return {
    state,
    initialized,
    loading,
    activeAction,
    error,
    rankings,
    rankingPage,
    atlas,
    progressCount,
    isComplete,
    isAuthenticated,
    showFirstVisit,
    bindingCountdown,
    currentChallenge,
    canReroll,
    pollResults,
    initialize,
    fetchToday,
    answerQuestion,
    vote,
    startBinding,
    verifyBinding,
    selfUnbind,
    chooseChallenge,
    rerollChallenge,
    checkChallenge,
    checkAssignment,
    createMakeup,
    redeem,
    loadAtlas,
    loadRankings,
    dismissFirstVisit,
  };
});
