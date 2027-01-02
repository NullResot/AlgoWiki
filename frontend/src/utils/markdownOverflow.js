// Bind only rendered blocks. Keep short formulae out of the tab sequence and
// let the browser handle scrolling, text selection and the arrow keys.
export function observeMarkdownOverflow(root) {
  const blocks = [...root.querySelectorAll(".katex-display, pre, table")].filter(
    (el) => !el.hasAttribute("tabindex") && !el.closest('[aria-hidden="true"]'),
  );
  if (!blocks.length) return;

  const view = root.ownerDocument.defaultView;
  const active = new Map();
  function update() {
    const scrollable = blocks.filter((el) => el.clientWidth > 0 && el.scrollWidth > el.clientWidth &&
      ["auto", "scroll"].includes(view.getComputedStyle(el).overflowX));
    const next = new Set(scrollable);
    for (const [el, restore] of active) {
      if (!next.has(el)) {
        restore();
        active.delete(el);
      }
    }
    for (const el of scrollable) {
      if (active.has(el)) continue;
      const attrs = { tabindex: "0" };
      if (!el.matches("table, [role]")) attrs.role = "group";
      if (!el.matches("[aria-label], [aria-labelledby]") && !el.caption) {
        const label = el.matches("table") ? "表格" : el.matches("pre") ? "代码" : "公式";
        attrs["aria-label"] = label + "，可用左右方向键滚动";
      }
      for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
      active.set(el, () => Object.keys(attrs).forEach((key) => el.removeAttribute(key)));
    }
  }

  const observer = view.ResizeObserver && new view.ResizeObserver(update);
  if (observer) {
    for (const block of blocks) {
      observer.observe(block);
      const math = block.querySelector(".katex");
      if (math) observer.observe(math);
    }
  } else {
    view.addEventListener("resize", update);
    update();
  }
  // A web font can change the scrollable width without resizing the block.
  root.ownerDocument.fonts?.addEventListener?.("loadingdone", update);
  return () => {
    observer?.disconnect();
    view.removeEventListener("resize", update);
    root.ownerDocument.fonts?.removeEventListener?.("loadingdone", update);
    for (const restore of active.values()) restore();
  };
}
