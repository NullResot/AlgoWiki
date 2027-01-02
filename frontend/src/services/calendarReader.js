function pageNumber(next) {
  if (!next) return null;
  // Only use the page number. Always request the same local API endpoint.
  const page = Number(new URL(next, "https://algowiki.invalid").searchParams.get("page"));
  if (!Number.isSafeInteger(page) || page < 1) throw new Error("日历分页异常");
  return page;
}

export async function readCalendarPages(fetchPage, includeHistory) {
  const events = new Map();
  let calendar;
  let page = 1;
  while (page) {
    const data = await fetchPage({
      order: "asc", page_size: 100, page, view: includeHistory ? "reader" : "agenda",
    });
    const rows = Array.isArray(data) ? data : data?.results;
    if (!Array.isArray(rows)) throw new Error("未能读取赛程");
    if (page === 1) calendar = data.calendar;
    for (const row of rows) events.set(row.id, row);
    const next = pageNumber(data.next);
    if (next && (next <= page || !rows.length)) throw new Error("日历分页异常");
    page = next;
  }

  const rows = Array.from(events.values());
  const complete = includeHistory || !calendar || calendar.count === rows.length;
  // The old endpoint ignores view, returning the entire list and sync times.
  if (!calendar) {
    const times = rows.map(row => Date.parse(row.last_synced_at)).filter(Number.isFinite);
    calendar = {
      count: rows.length,
      sources: [],
      latest_sync_at: times.length ? new Date(Math.max(...times)).toISOString() : "",
    };
  }
  return { rows, calendar, complete };
}

export function finishedCount(sources, selected, activeCount, visiblePast) {
  const total = sources.reduce((sum, site) => sum + (selected.includes(site.key) ? site.count : 0), 0);
  return Math.max(visiblePast, total - activeCount);
}
