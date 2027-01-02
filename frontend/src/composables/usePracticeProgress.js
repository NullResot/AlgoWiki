import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue";
import api, { isRequestCanceled } from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { extractApiError } from "../utils/format";
import {
  bookmarkKey, guestProgressKey, localContestKey, localContestOptions, localContests,
  readGuestProgress, remainingGuestContests, updateGuestProgress, validProgress,
} from "../utils/training";

export function usePracticeProgress() {
  const auth = useAuthStore();
  const ui = useUiStore();
  const owner = computed(() => auth.isAuthenticated ? auth.user?.id || "pending" : null);
  const items = shallowRef([]);
  const lookup = computed(() => new Map(items.value.map((item) => [bookmarkKey(item), item])));
  function statusFor(entry) {
    const saved = lookup.value.get(bookmarkKey(entry));
    return saved?.source_key && saved.source_key === entry.source_key ? saved.status : "";
  }
  const error = ref("");
  const loading = ref(false);
  const saving = ref(null);
  const localItems = shallowRef([]);
  const importOptions = computed(() => owner.value ? localContestOptions(localItems.value) : []);
  let closed = false;
  let controller;

  async function refresh() {
    if (saving.value) return;
    controller?.abort();
    error.value = "";
    const account = owner.value;
    localItems.value = readGuestProgress();
    if (!account || account === "pending") {
      items.value = account ? [] : localItems.value;
      loading.value = account === "pending";
      return;
    }
    loading.value = true;
    const current = new AbortController();
    controller = current;
    try {
      const { data } = await api.get("/training/progress/", { signal: current.signal, __skipAuthRetry: true });
      if (!current.signal.aborted && owner.value === account) items.value = validProgress(data);
    } catch (err) {
      if (!current.signal.aborted && !isRequestCanceled(err)) {
        error.value = extractApiError(err, "赛事收藏暂时无法同步");
      }
    } finally {
      if (!current.signal.aborted) loading.value = false;
    }
  }

  async function change(entry, status) {
    if (saving.value || loading.value || error.value) return false;
    const account = owner.value;
    saving.value = entry.id;
    try {
      if (account) {
        const endpoint = `/training/progress/${entry.id}/`;
        const { data } = status
          ? await api.post(endpoint, { account, status, source_key: entry.source_key })
          : await api.delete(endpoint, { params: { account, source_key: entry.source_key } });
        if (owner.value !== account) return false;
        const rest = items.value.filter((item) => bookmarkKey(item) !== bookmarkKey(entry));
        items.value = status ? [data, ...rest] : rest;
      } else {
        const next = updateGuestProgress(localContests(), entry, status, Date.now());
        if (next.length > 100) {
          ui.info("本机已记录 100 场。请移除旧记录或登录后使用账号保存。");
          return false;
        }
        localStorage.setItem(guestProgressKey, JSON.stringify(next));
        items.value = localItems.value = next;
      }
      return true;
    } catch (err) {
      if (owner.value === account) {
        ui.error(account ? extractApiError(err, "收藏保存失败，请重试") : "浏览器无法保存收藏，请允许本地存储或登录后重试。");
      }
      return false;
    } finally {
      if (owner.value === account) saving.value = null;
    }
  }

  function onStorage(event) {
    if (event.key !== guestProgressKey && event.key) return;
    localItems.value = readGuestProgress();
    if (!owner.value) items.value = localItems.value;
  }

  function removeLocal(entry) {
    if (saving.value) return;
    try {
      const rows = localContests().filter(row => localContestKey(row) !== localContestKey(entry));
      localStorage.setItem(guestProgressKey, JSON.stringify(rows));
      localItems.value = rows;
      if (!owner.value) items.value = rows;
    } catch {
      ui.error("浏览器不允许修改本机记录。");
    }
  }

  async function importGuest(pending) {
    const account = owner.value;
    if (!account || account === "pending" || saving.value || loading.value || !pending?.length) return;
    const confirmed = await ui.confirm({
      title: "导入到当前账号？",
      message: "将核对所选 " + pending.length + " 场赛事并加入「" + auth.user.username +
        "」的收藏。已下架或来源变化的场次会留在本机。",
      confirmText: "确认导入",
      cancelText: "暂不导入",
    });
    if (!confirmed || closed || owner.value !== account || saving.value) return;
    saving.value = "import";
    try {
      const present = new Set(localContests().map(localContestKey));
      if (!pending.every(row => present.has(localContestKey(row)))) {
        ui.info("本机收藏已变化，请重新核对选择。");
        return;
      }
      const entries = pending.map(({ id, status, source_key }) => ({ id, status, source_key }));
      const { data } = await api.post("/training/progress/", { account, entries });
      if (owner.value !== account) return;
      if (data?.account !== account || !Array.isArray(data.confirmed_items)) throw new Error("导入结果无法确认，本机收藏仍保留。");
      const accepted = data.confirmed_items;
      try {
        const remaining = remainingGuestContests(localContests(), pending, accepted);
        localStorage.setItem(guestProgressKey, JSON.stringify(remaining));
      } catch {
        ui.info("账号已收藏核对通过的赛事，本机记录未能移除。");
        return;
      }
      ui.info(accepted.length === pending.length
        ? "已同步 " + accepted.length + " 场，账号原有收藏已保留。"
        : "已同步 " + accepted.length + " 场。其余场次无法确认来源，已保留在本机。");
    } catch (err) {
      if (owner.value === account) ui.error(extractApiError(err, "导入未完成，本机收藏仍保留。"));
    } finally {
      if (owner.value === account) {
        saving.value = null;
        if (!closed) await refresh();
      }
    }
  }

  watch(owner, () => {
    items.value = [];
    saving.value = null;
    refresh();
  }, { immediate: true, flush: "sync" });
  onMounted(() => window.addEventListener("storage", onStorage));
  onBeforeUnmount(() => {
    closed = true;
    controller?.abort();
    window.removeEventListener("storage", onStorage);
  });
  return { items, statusFor, loading, error, saving, refresh, change, localItems, importOptions, importGuest, removeLocal };
}
