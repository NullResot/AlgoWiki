import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue";
import api, { isRequestCanceled } from "../services/api";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { extractApiError } from "../utils/format";
import { guestProgressKey, readGuestProgress, updateGuestProgress, validProgress } from "../utils/training";

export function usePracticeProgress() {
  const auth = useAuthStore();
  const ui = useUiStore();
  const owner = computed(() => auth.isAuthenticated ? auth.user?.id || "pending" : null);
  const items = shallowRef([]);
  const lookup = computed(() => new Map(items.value.map((item) => [item.id, item.status])));
  const active = computed(() => items.value.filter((item) => item.status !== "reviewed"));
  const error = ref("");
  const loading = ref(false);
  const saving = ref(null);
  const guestCount = ref(0);
  let controller;

  async function refresh() {
    if (saving.value) return;
    controller?.abort();
    error.value = "";
    const account = owner.value;
    guestCount.value = account ? readGuestProgress().length : 0;
    if (!account || account === "pending") {
      items.value = account ? [] : readGuestProgress();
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
        error.value = extractApiError(err, "补题进度暂时无法同步");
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
        const { data } = status ? await api.post(endpoint, { status }) : await api.delete(endpoint);
        if (owner.value !== account) return false;
        const rest = items.value.filter((item) => item.id !== entry.id);
        items.value = status ? [data, ...rest] : rest;
      } else {
        const next = updateGuestProgress(readGuestProgress(), entry, status);
        if (next.length > 100) {
          ui.info("本机已记录 100 场。请移除旧记录或登录后使用账号保存。");
          return false;
        }
        localStorage.setItem(guestProgressKey, JSON.stringify(next));
        items.value = next;
      }
      return true;
    } catch (err) {
      if (owner.value === account) {
        ui.error(account ? extractApiError(err, "进度保存失败，请重试") : "浏览器无法保存进度，请允许本地存储或登录后重试。");
      }
      return false;
    } finally {
      if (owner.value === account) saving.value = null;
    }
  }

  function onStorage(event) {
    if (event.key !== guestProgressKey && event.key) return;
    if (!owner.value) items.value = readGuestProgress();
    else guestCount.value = readGuestProgress().length;
  }

  async function importGuest() {
    const account = owner.value;
    const pending = readGuestProgress();
    if (!account || account === "pending" || saving.value || loading.value || !pending.length) return;
    const confirmed = await ui.confirm({
      title: "将本机的游客进度转到当前账号？",
      message: `请确认这 ${pending.length} 场是你本人的记录。导入到 ${auth.user.username} 后，账号已有的进度优先，已同步的游客记录会从这台设备移除。`,
      confirmText: "确认导入",
      cancelText: "暂不导入",
    });
    if (!confirmed || owner.value !== account || saving.value) return;
    saving.value = "import";
    try {
      const { data } = await api.post("/training/progress/", pending.map(({ id, status }) => ({ id, status })));
      if (owner.value !== account) return;
      const synced = new Set(data.confirmed);
      const remaining = readGuestProgress().filter((item) =>
        !synced.has(item.id) || !pending.some((row) => row.id === item.id && row.status === item.status)
      );
      localStorage.setItem(guestProgressKey, JSON.stringify(remaining));
      ui.info(synced.size ? `已同步 ${synced.size} 场，账号原有进度已保留。` : "这些比赛已不在补题列表中。");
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
  return { items, lookup, active, loading, error, saving, refresh, change, guestCount, importGuest };
}
