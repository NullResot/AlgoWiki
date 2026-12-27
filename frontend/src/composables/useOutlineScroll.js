import { onBeforeUnmount } from "vue";
import { outlineTarget, prefersReducedMotion } from "../utils/motion";

export function useOutlineScroll() {
  let frame = 0;
  let manualUntil = 0;

  function stop() {
    cancelAnimationFrame(frame);
    frame = 0;
  }

  function manual() {
    stop();
    manualUntil = performance.now() + 650;
  }

  function follow(box, top, height, immediate = false) {
    stop();
    if (!box || (!immediate && performance.now() < manualUntil)) return;
    const start = box.scrollTop;
    const goal = outlineTarget(start, box.clientHeight, box.scrollHeight, top, height);
    if (goal === null || goal === start) return;
    const distance = goal - start;
    if (immediate || prefersReducedMotion() || Math.abs(distance) > box.clientHeight) {
      box.scrollTop = goal;
      return;
    }
    const began = performance.now();
    function move(now) {
      const t = Math.max(0, Math.min(1, (now - began) / 190));
      box.scrollTop = start + distance * (1 - (1 - t) ** 3);
      frame = t < 1 ? requestAnimationFrame(move) : 0;
    }
    frame = requestAnimationFrame(move);
  }

  onBeforeUnmount(stop);
  return { follow, manual, stop };
}
