import { onScopeDispose, reactive } from "vue";
import { retryAfter, retrySeconds } from "../utils/retryAfter.js";

// One deadline per action. Sending a code must never block verifying it.
export function useCooldown() {
  const state = reactive({ seconds: 0, limited: false, start, handleError });
  let deadline = 0;
  let timer;
  let disposed = false;

  function stop() {
    clearInterval(timer);
    timer = undefined;
    globalThis.document?.removeEventListener("visibilitychange", refresh);
    globalThis.window?.removeEventListener("pageshow", refresh);
  }

  function refresh() {
    state.seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    if (!state.seconds) {
      state.limited = false;
      stop();
    }
  }

  function start(value, limited = false) {
    const seconds = retrySeconds(value);
    if (disposed || !seconds) return false;
    deadline = Date.now() + seconds * 1000;
    state.limited = limited;
    state.seconds = seconds;
    if (timer === undefined) {
      timer = setInterval(refresh, 1000);
      globalThis.document?.addEventListener("visibilitychange", refresh);
      globalThis.window?.addEventListener("pageshow", refresh);
    }
    return true;
  }

  function handleError(error) {
    return error?.response?.status === 429 && start(retryAfter(error.response), true);
  }

  onScopeDispose(() => {
    disposed = true;
    stop();
  });
  return state;
}
