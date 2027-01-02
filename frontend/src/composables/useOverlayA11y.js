import { nextTick, onBeforeUnmount, watch } from "vue";

let lockCount = 0;
let prevHtmlOverflow = "";
let prevBodyOverflow = "";
const overlayStack = [];
let keyListenerAttached = false;
const FOCUSABLE_SELECTOR = [
  "a[href]",
  "button:not([disabled])",
  'input:not([disabled]):not([type="hidden"])',
  "select:not([disabled])",
  "textarea:not([disabled])",
  '[tabindex]:not([tabindex="-1"])',
].join(", ");

function lockBodyScroll() {
  if (typeof document === "undefined") return;
  if (lockCount === 0) {
    prevHtmlOverflow = document.documentElement.style.overflow;
    prevBodyOverflow = document.body.style.overflow;
    document.documentElement.style.overflow = "hidden";
    document.body.style.overflow = "hidden";
  }
  lockCount += 1;
}

function unlockBodyScroll() {
  if (typeof document === "undefined" || lockCount <= 0) return;
  lockCount -= 1;
  if (lockCount === 0) {
    document.documentElement.style.overflow = prevHtmlOverflow;
    document.body.style.overflow = prevBodyOverflow;
  }
}

export function hasActiveOverlay() {
  return overlayStack.length > 0;
}

function handleGlobalKeydown(event) {
  const top = overlayStack[overlayStack.length - 1];
  if (!top || event.defaultPrevented) return;
  if (event.key === "Escape") {
    event.preventDefault();
    top.onClose?.();
    return;
  }
  const container = top.containerRef?.value;
  if (event.key !== "Tab" || !container) return;
  const targets = Array.from(container.querySelectorAll(FOCUSABLE_SELECTOR))
    .filter((node) => node.tabIndex >= 0 && node.getClientRects().length && getComputedStyle(node).visibility !== "hidden");
  if (!targets.length) {
    event.preventDefault();
    container.focus({ preventScroll: true });
    return;
  }
  const first = targets[0];
  const last = targets[targets.length - 1];
  const focused = document.activeElement;
  if (!container.contains(focused) || focused === container || (event.shiftKey ? focused === first : focused === last)) {
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }
}

function syncKeyListener() {
  if (typeof window === "undefined") return;
  if (overlayStack.length > 0 && !keyListenerAttached) {
    window.addEventListener("keydown", handleGlobalKeydown);
    keyListenerAttached = true;
  } else if (overlayStack.length === 0 && keyListenerAttached) {
    window.removeEventListener("keydown", handleGlobalKeydown);
    keyListenerAttached = false;
  }
}

export function useOverlayA11y(isOpenOrOptions, onCloseArg, optionsArg = {}) {
  const isConfigObject =
    Boolean(isOpenOrOptions) &&
    typeof isOpenOrOptions === "object" &&
    typeof isOpenOrOptions !== "function" &&
    !("value" in isOpenOrOptions);
  const config = isConfigObject ? isOpenOrOptions : optionsArg || {};
  const isOpen = isConfigObject ? config.isOpen : isOpenOrOptions;
  const onClose = isConfigObject ? config.onClose : onCloseArg;
  const { lockScroll = true, closeOnEscape = true, containerRef = null } = config;
  let active = false;
  let previousFocus = null;
  const entry = {
    containerRef,
    onClose: () => {
      if (closeOnEscape && typeof onClose === "function") {
        onClose();
      }
    },
  };

  function focusOverlayContainer() {
    if (!active || typeof document === "undefined") return;
    const container = containerRef?.value;
    if (!container || typeof container.contains !== "function") return;
    if (container.contains(document.activeElement)) return;
    const candidates = Array.from(container.querySelectorAll(FOCUSABLE_SELECTOR));
    const target = candidates.find(
      (node) => node instanceof HTMLElement && node.getClientRects().length > 0
    );
    if (target) {
      target.focus({ preventScroll: true });
      return;
    }
    if (typeof container.focus === "function") {
      if (!container.hasAttribute("tabindex")) {
        container.setAttribute("tabindex", "-1");
      }
      container.focus({ preventScroll: true });
    }
  }

  function activate() {
    if (active) return;
    active = true;
    if (typeof document !== "undefined" && document.activeElement instanceof HTMLElement) {
      previousFocus = document.activeElement;
    } else {
      previousFocus = null;
    }
    if (lockScroll) lockBodyScroll();
    if (closeOnEscape || containerRef) {
      overlayStack.push(entry);
      syncKeyListener();
    }
    if (containerRef) {
      nextTick(() => {
        if (!active) return;
        focusOverlayContainer();
      });
    }
  }

  function deactivate(restoreFocus = true) {
    if (!active) return;
    active = false;
    if (lockScroll) unlockBodyScroll();
    const index = overlayStack.lastIndexOf(entry);
    if (index >= 0) {
      overlayStack.splice(index, 1);
      syncKeyListener();
    }
    const targetToRestore = previousFocus;
    previousFocus = null;
    if (restoreFocus && targetToRestore && typeof targetToRestore.focus === "function") {
      window.setTimeout(() => {
        if (targetToRestore.isConnected) {
          targetToRestore.focus({ preventScroll: true });
        }
      }, 0);
    }
  }

  watch(
    () => Boolean(typeof isOpen === "function" ? isOpen() : isOpen?.value),
    (open) => {
      if (open) activate();
      else deactivate(config.restoreFocus !== false);
    },
    { immediate: true }
  );

  onBeforeUnmount(() => {
    deactivate(false);
  });
}
