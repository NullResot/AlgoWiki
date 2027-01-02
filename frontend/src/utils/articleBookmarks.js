export const articleBookmarksKey = "algowiki_guest_articles_v1";
export const localArticleLimit = 100;

export function articleIdentity(article) {
  if (!Number.isSafeInteger(article?.id) || article.id < 1) return "";
  const created = article.created_at;
  if (typeof created !== "string" || created.length > 48 || !Number.isFinite(Date.parse(created))) return "";
  return article.id + "@" + created;
}

export function localArticles(storage = localStorage) {
  const source = storage.getItem(articleBookmarksKey);
  const records = source ? JSON.parse(source) : [];
  if (!Array.isArray(records)) throw new Error("Invalid article bookmarks");
  const seen = new Set();
  const entries = [];
  for (const item of records) {
    if (!articleIdentity(item) || seen.has(item.id) || typeof item.title !== "string") continue;
    if (!Number.isSafeInteger(item.saved_at) || item.saved_at <= 0) continue;
    seen.add(item.id);
    entries.push({
      id: item.id, title: item.title.slice(0, 220), created_at: item.created_at, saved_at: item.saved_at,
    });
    if (entries.length >= localArticleLimit) break;
  }
  return entries;
}

export function toggleLocalArticle(article, storage = localStorage) {
  const key = articleIdentity(article);
  if (!key || article.status !== "published" || !article.can_share || article.__demo) return "unavailable";
  const list = localArticles(storage);
  const sameNumber = list.find(item => item.id === article.id);
  if (sameNumber && articleIdentity(sameNumber) !== key) return "changed";
  if (!sameNumber && list.length >= localArticleLimit) return "full";
  const next = sameNumber
    ? list.filter(item => item.id !== article.id)
    : [{
      id: article.id, title: String(article.title || "").slice(0, 220),
      created_at: article.created_at, saved_at: Date.now(),
    }, ...list];
  storage.setItem(articleBookmarksKey, JSON.stringify(next));
  return sameNumber ? "removed" : "saved";
}

export function removeLocalCopies(entries, storage = localStorage) {
  // Read again after confirmation or a network round trip. Another tab may
  // have saved the same article again in the meantime.
  const remove = new Map(entries.map(item => [articleIdentity(item), item.saved_at]));
  const remaining = localArticles(storage).filter(
    item => remove.get(articleIdentity(item)) !== item.saved_at,
  );
  if (remaining.length) storage.setItem(articleBookmarksKey, JSON.stringify(remaining));
  else storage.removeItem(articleBookmarksKey);
  return remaining;
}
