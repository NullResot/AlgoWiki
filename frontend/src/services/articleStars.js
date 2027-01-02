import api from "./api.js";

// A submitted change belongs to the account, not to the current page. Keep
// only in-flight requests. A different chapter never waits for this one.
const pending = new Set();

export async function setArticleStar(account, articleId, starred) {
  const request = api.post("/articles/" + articleId + (starred ? "/star/" : "/unstar/"), { account });
  const entry = { account, articleId, request };
  pending.add(entry);
  try {
    const { data } = await request;
    if (data?.starred !== starred) throw new Error("未能确认收藏状态，请刷新后重试。");
  } finally {
    pending.delete(entry);
  }
}

export function waitForArticleStars(account, articleId) {
  const requests = Array.from(pending)
    .filter(entry => entry.account === account && (articleId == null || entry.articleId === articleId))
    .map(entry => entry.request);
  return Promise.allSettled(requests);
}
