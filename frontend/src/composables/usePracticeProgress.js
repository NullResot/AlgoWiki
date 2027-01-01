import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue";
import api, { isRequestCanceled } from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { extractApiError } from "../utils/format";
import { bookmarkKey, guestProgressKey, readGuestProgress, updateGuestProgress, validProgress } from "../utils/training";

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
  const guestCount = computed(() => owner.value ? localItems.value.length : 0);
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
      const { data } = await api.get("/training/progress/", { signal: current.signal });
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
        const { data } = status ? await api.post(endpoint, { status, source_key: entry.source_key }) : await api.delete(endpoint, { params: { source_key: entry.source_key } });
        if (owner.value !== account) return false;
        const rest = items.value.filter((item) => bookmarkKey(item) !== bookmarkKey(entry));
        items.value = status ? [data, ...rest] : rest;
      } else {
        const next = updateGuestProgress(readGuestProgress(), entry, status);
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
      const rows = readGuestProgress().filter((row) =>
        row.id !== entry.id || row.source_key !== entry.source_key
      );
      localStorage.setItem(guestProgressKey, JSON.stringify(rows));
      localItems.value = rows;
      if (!owner.value) items.value = rows;
    } catch {
      ui.error("浏览器不允许修改本机记录。");
    }
  }

  async function importGuest() {
    const account = owner.value;
    const pending = readGuestProgress().filter((item) => item.source_key);
    if (!account || account === "pending" || saving.value || loading.value) return;
    if (!pending.length) {
      ui.info("没有能核对来源的场次，请在本机收藏中移除旧条目后重新收藏。");
      return;
    }
    const confirmed = await ui.confirm({
      title: "将本机的游客收藏转到当前账号？",
      message: `请确认这 ${pending.length} 场是你本人的收藏。导入到 ${auth.user.username} 后，账号已有的收藏优先，已同步的游客收藏会从这台设备移除。`,
      confirmText: "确认导入",
      cancelText: "暂不导入",
    });
    if (!confirmed || owner.value !== account || saving.value) return;
    saving.value = "import";
    try {
      const payload = pending.map(({ id, status, source_key }) => ({ id, status, source_key }));
      const { data } = await api.post("/training/progress/", payload);
      if (owner.value !== account) return;
      // An older API acknowledges only numeric IDs. Never drop an ambiguous
      // local entry when a catalog has reused its number.
      const accepted = data.confirmed_items || pending.filter(row =>
        data.confirmed?.includes(row.id) && pending.filter(item => item.id === row.id).length === 1
      );
      const synced = new Set(accepted.map(bookmarkKey));
      const remaining = readGuestProgress().filter(item =>
        !synced.has(bookmarkKey(item)) || !pending.some(row =>
          bookmarkKey(row) === bookmarkKey(item) && row.status === item.status
        )
      );
      localStorage.setItem(guestProgressKey, JSON.stringify(remaining));
      ui.info(synced.size === pending.length
        ? `已同步 ${synced.size} 场，账号原有收藏已保留。`
        : `已同步 ${synced.size} 场。其余场次已变化，请在本机收藏中核对或移除。`);
    } catch (err) {
      if (owner.value === account) ui.error(extractApiError(err, "同步未完成，请重试。"));
    } finally {
      if (owner.value === account) {
        saving.value = null;
        await refresh();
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
    controller?.abort();
    window.removeEventListener("storage", onStorage);
  });
  return { items, statusFor, loading, error, saving, refresh, change, localItems, guestCount, importGuest, removeLocal };
}
