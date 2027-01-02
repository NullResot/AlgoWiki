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

export function fragmentId(fragment) {
  const raw = String(fragment || "").replace(/^#/, "");
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export function goToReadingTarget(target) {
  if (!target) return;
  const dialog = target.ownerDocument.activeElement?.closest('[aria-modal="true"]');
  if (dialog && !dialog.contains(target)) return;
  if (target.matches("h1, h2, h3, h4, h5, h6")) {
    // Jump to the section without adding every heading to the Tab sequence.
    if (!target.hasAttribute("tabindex")) target.tabIndex = -1;
    target.focus({ preventScroll: true });
  }
  safeScrollIntoView(target, { block: "start" });
}
