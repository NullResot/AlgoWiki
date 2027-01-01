export const progressLabels = Object.freeze({
  planned: "待补",
  reviewing: "复盘中",
  reviewed: "已复盘",
});

export const guestProgressKey = "algowiki_guest_practice_v1";

export function validProgress(rows) {
  if (!Array.isArray(rows)) return [];
  const seen = new Set();
  return rows.filter((row) => {
    if (!Number.isSafeInteger(row?.id) || row.id <= 0 || seen.has(row.id)) return false;
    if (!Object.prototype.hasOwnProperty.call(progressLabels, row.status)) return false;
    if (typeof row.short_name !== "string" || !Number.isInteger(row.year)) return false;
    if (row.source_key != null && (typeof row.source_key !== "string" || row.source_key.length > 200)) return false;
    seen.add(row.id);
    return true;
  });
}

export function updateGuestProgress(rows, entry, status) {
  const others = rows.filter((item) => item.id !== entry.id);
  if (!status) return others;
  const { id, year, short_name, source_key } = entry;
  return validProgress([{ id, year, short_name, source_key, status }, ...others]);
}

export function readGuestProgress() {
  try {
    return validProgress(JSON.parse(localStorage.getItem(guestProgressKey))).slice(0, 100);
  } catch {
    return [];
  }
}

export function readingKey(userId) {
  return userId ? `algowiki_reading_user_${userId}` : "algowiki_reading_guest";
}

export function rememberArticle(userId, article, category) {
  if (article?.status !== "published" || article.__demo || !Number.isSafeInteger(article.id)) return;
  try {
    localStorage.setItem(readingKey(userId), JSON.stringify({
      id: article.id,
      title: article.title,
      category: String(category || ""),
    }));
  } catch {
    // Reading still works when the browser blocks local storage.
  }
}

export function lastReading(userId) {
  try {
    const row = JSON.parse(localStorage.getItem(readingKey(userId)));
    if (Number.isSafeInteger(row?.id) && row.id > 0 && typeof row.title === "string" && row.title) {
      return { id: row.id, title: row.title.slice(0, 220), category: String(row.category || "") };
    }
  } catch {
    // No saved reading in this browser.
  }
  return null;
}

export function readingRoute(row) {
  return row.category
    ? { name: "wiki", query: { category: row.category, article: String(row.id) } }
    : { name: "article", params: { id: row.id } };
}

export function starterRoute(level, id) {
  return { name: "training", params: { level }, query: id ? { task: id } : {} };
}

function warmupKey(userId) {
  return userId ? "algowiki_warmup_user_" + userId : "algowiki_warmup_guest";
}

export function rememberWarmup(userId, level, task) {
  try {
    if (!task) localStorage.removeItem(warmupKey(userId));
    else localStorage.setItem(warmupKey(userId), JSON.stringify({ level, id: task.id }));
  } catch { /* Training remains usable with storage disabled. */ }
}

export function lastWarmup(userId) {
  try {
    const saved = JSON.parse(localStorage.getItem(warmupKey(userId)));
    if (["start", "basics"].includes(saved?.level) && typeof saved.id === "string" && /^P\d{4,6}$/.test(saved.id)) {
      return { level: saved.level, id: saved.id };
    }
  } catch { /* No usable local record. */ }
  return null;
}

// Keep custom titles configured by the site owner, but disambiguate the original labels.
const sectionNames = {
  calendar: ["线上赛历", "常规赛", "比赛日历表", "比赛日历"],
  schedule: ["线下赛程", "锦标赛", "赛事时刻表"],
  notice: ["赛事公告"],
  tricks: ["解题技巧", "trick技巧", "Trick 技巧"],
  practice: ["历年补题", "补题链接"],
};

export function sectionTitle(section) {
  const title = String(section?.title || "").trim();
  const names = sectionNames[section?.builtin_view];
  return names && (!title || names.includes(title)) ? names[0] : title;
}

export function zoneRoute(sections, view, query = {}) {
  const section = sections.find((item) =>
    item.is_visible !== false && item.target_type === "builtin" && item.builtin_view === view
  );
  return section ? { name: "competitions", query: { ...query, tab: section.key } } : null;
}

export function resolveZoneTab(sections, requested, query = {}) {
  const visible = sections.filter((item) => item.is_visible !== false);
  const key = String(requested || "").trim();
  const byKey = visible.find((item) => item.key === key);
  const intent = [["practice", "practice"], ["notice", "notice"], ["schedule", "schedule"], ["trick", "tricks"]]
    .find(([field]) => /^[1-9]\d*$/.test(String(query[field] || "")))?.[1];
  const builtin = (view) => visible.find((item) => item.target_type === "builtin" && item.builtin_view === view);
  if (intent && !byKey) return builtin(intent)?.key || "";
  return byKey?.key || builtin(key)?.key || (key ? "" : visible[0]?.key || "");
}

export const stageKeywords = { start: "完全小白", basics: "有语法基础", team: "有一定题量" };

export function stageRoute(guides, level) {
  const match = guides.find((row) => row.title.includes(stageKeywords[level]));
  return match ? readingRoute(match) : { name: "wiki", query: { level } };
}
