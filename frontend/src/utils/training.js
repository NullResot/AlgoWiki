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
    seen.add(row.id);
    return true;
  });
}

export function updateGuestProgress(rows, entry, status) {
  const others = rows.filter((item) => item.id !== entry.id);
  if (!status) return others;
  const { id, year, short_name } = entry;
  return validProgress([{ id, year, short_name, status }, ...others]);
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
