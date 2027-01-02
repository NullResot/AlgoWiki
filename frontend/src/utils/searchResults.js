// Refreshing a published item between pages can move it across an offset.
// Keep what the student has already seen and ignore repeated identities.
export function appendSearchPage(current, page) {
  if (!page || page.key !== current.key || !Array.isArray(page.results) ||
      (page.next_cursor && page.next_cursor === current.next_cursor)) {
    throw new Error("页面数据已变化，请重试");
  }
  const byId = new Map();
  for (const row of [...current.results, ...page.results]) {
    byId.set(row.type + ":" + row.id, row);
  }
  const results = [...byId.values()];
  return {
    ...current,
    results,
    count: results.length + Number(Boolean(page.next_cursor)),
    count_is_lower_bound: Boolean(page.next_cursor),
    next_cursor: page.next_cursor || null,
  };
}

export function searchProblem(status) {
  if (status === 400) return "请把搜索词缩短到三个关键词以内，例如「2025 沈阳」。";
  if (status === 429) return "搜索较频繁，请稍等片刻再试。";
  return "暂时无法取得搜索结果，请稍后重试。";
}

export function withoutDefinition(group, answer) {
  if (group.key !== "wiki" || answer?.kind !== "glossary") return group;
  const source = answer.url.split("?")[0];
  const results = group.results.filter(item => item.url !== source);
  const removed = group.results.length - results.length;
  return removed ? { ...group, results, count: Math.max(0, Number(group.count) - removed) } : group;
}

export function retrySeconds(value, now = Date.now()) {
  const raw = String(value ?? "").trim();
  if (!raw) return 0;
  const seconds = /^\d+$/.test(raw) ? Number(raw) : (Date.parse(raw) - now) / 1000;
  return Number.isFinite(seconds) && seconds > 0 ? Math.min(Math.ceil(seconds), 3600) : 0;
}
