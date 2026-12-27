export function prefersReducedMotion() {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function safeScrollBehavior(preferred = "smooth") {
  return prefersReducedMotion() ? "auto" : preferred;
}

export function safeScrollTo(options = {}) {
  if (typeof window === "undefined") return;
  const { behavior = "smooth", ...rest } = options;
  window.scrollTo({
    ...rest,
    behavior: safeScrollBehavior(behavior),
  });
}

export function safeScrollIntoView(element, options = {}) {
  if (!element || typeof element.scrollIntoView !== "function") return;
  const { behavior = "smooth", block = "nearest", inline = "nearest" } = options;
  element.scrollIntoView({
    block,
    inline,
    behavior: safeScrollBehavior(behavior),
  });
}

// Long animated jumps pass through lazy images and can stop at a stale offset.
export function headingScrollBehavior(distance, viewportHeight) {
  return Math.abs(distance) > viewportHeight * 2 ? "instant" : "smooth";
}


// Leave reading room at both edges. Move farther inward than the trigger
// threshold so small changes around a heading don't reverse the scroll.
export function outlineTarget(scrollTop, height, total, top, rowHeight) {
  if (!height || total <= height) return null;
  const room = Math.max(0, height - rowHeight);
  const relative = top - scrollTop;
  const margin = Math.min(96, room * 0.22);
  if (relative >= margin && relative <= room - margin) return null;
  const inset = Math.min(176, room * 0.4);
  const goal = relative < margin ? top - inset : top + rowHeight + inset - height;
  return Math.min(total - height, Math.max(0, Math.round(goal)));
}
