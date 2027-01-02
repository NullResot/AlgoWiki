// Imported once as private contest references. No solve status is exposed in the reader.
export const savedRecordTypes = ["planned", "reviewing", "reviewed"];

export const guestProgressKey = "algowiki_guest_practice_v1";

export const competitionLabel = "赛事资料";

export function wikiSectionRoute(sections, title) {
  const section = sections.find(row => row.label.includes(title));
  return section ? { name: "wiki", query: { category: section.slug } } : null;
}

export function contestReference(item) {
  return { practice: item.id, source: item.source_key };
}

export function bookmarkKey(item) {
  return JSON.stringify([item.id, item.source_key || ""]);
}

export function validProgress(rows) {
  if (!Array.isArray(rows)) return [];
  const seen = new Set();
  return rows.filter((row) => {
    if (!Number.isSafeInteger(row?.id) || row.id <= 0) return false;
    if (!savedRecordTypes.includes(row.status)) return false;
    if (typeof row.short_name !== "string" || !Number.isInteger(row.year)) return false;
    if (row.source_key != null && (typeof row.source_key !== "string" || row.source_key.length > 200)) return false;
    const key = bookmarkKey(row);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

export function updateGuestProgress(rows, entry, status, savedAt) {
  const others = rows.filter((item) => bookmarkKey(item) !== bookmarkKey(entry));
  if (!status) return others;
  const { id, year, short_name, source_key } = entry;
  const row = { id, year, short_name, source_key, status };
  if (Number.isSafeInteger(savedAt)) row.saved_at = savedAt;
  return validProgress([row, ...others]);
}

export function localContestKey(row) {
  return JSON.stringify([bookmarkKey(row), row.status, row.saved_at || 0]);
}

export function localContestOptions(rows) {
  return rows.map(item => ({
    key: localContestKey(item), label: item.year + " " + item.short_name, item, disabled: !item.source_key,
  }));
}

export function remainingGuestContests(rows, pending, confirmed) {
  const accepted = new Set(confirmed.map(bookmarkKey));
  const copied = new Set(pending.filter(row => accepted.has(bookmarkKey(row))).map(localContestKey));
  return rows.filter(item => !copied.has(localContestKey(item)));
}

export function localContests(storage = localStorage) {
  const source = storage.getItem(guestProgressKey);
  const records = source ? JSON.parse(source) : [];
  if (!Array.isArray(records)) throw new Error("Invalid contest bookmarks");
  return validProgress(records).slice(0, 100);
}

export function readGuestProgress() {
  try {
    return localContests();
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

// Keep custom titles configured by the site owner, but disambiguate the original labels.
const sectionNames = {
  calendar: ["线上赛历", "常规赛", "比赛日历表", "比赛日历"],
  schedule: ["线下赛程", "锦标赛", "赛事时刻表"],
  notice: ["赛事公告"],
  tricks: ["竞赛技巧", "解题技巧", "trick技巧", "Trick 技巧"],
  practice: ["历年赛事", "历年补题", "补题链接"],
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
  const intent = [["practice", "practice"], ["notice", "notice"], ["schedule", "schedule"], ["trick", "tricks"], ["event", "calendar"]]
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
