import { onBeforeUnmount, onMounted, ref, toValue, watch } from "vue";
import { nextCalendarDelay } from "../utils/contestCalendar.js";

export function useContestClock(events) {
  const tick = ref(Date.now());
  let timer;
  let active = false;

  function sync() {
    if (!active) return;
    window.clearTimeout(timer);
    if (document.hidden) return;
    const current = Date.now();
    tick.value = current;
    timer = window.setTimeout(sync, nextCalendarDelay(toValue(events), current));
  }

  watch(events, sync, { flush: "post" });
  onMounted(() => {
    active = true;
    document.addEventListener("visibilitychange", sync);
    window.addEventListener("pageshow", sync);
    sync();
  });
  onBeforeUnmount(() => {
    active = false;
    window.clearTimeout(timer);
    document.removeEventListener("visibilitychange", sync);
    window.removeEventListener("pageshow", sync);
  });
  return tick;
}
