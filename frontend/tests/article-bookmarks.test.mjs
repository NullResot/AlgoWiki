import assert from "node:assert/strict";
import test from "node:test";
import {
  articleBookmarksKey, articleIdentity, localArticles, removeLocalCopies, toggleLocalArticle,
} from "../src/utils/articleBookmarks.js";

function browser() {
  const data = new Map();
  return {
    getItem: key => data.get(key) ?? null,
    setItem: (key, value) => data.set(key, value),
    removeItem: key => data.delete(key),
  };
}

function post(id) {
  return { id, created_at: "2027-01-02T10:15:16.233441+08:00", title: "章节 " + id, status: "published", can_share: true };
}

test("guest article saves contain only public titles and identifiers, with a local save time", () => {
  const storage = browser();
  assert.equal(toggleLocalArticle({ ...post(1), content_md: "body", author: "person" }, storage), "saved");
  assert.equal(toggleLocalArticle(post(2), storage), "saved");
  const records = localArticles(storage);
  assert.deepEqual(records.map(r => r.id), [2, 1]);
  assert.deepEqual(Object.keys(records[1]).sort(), ["created_at", "id", "saved_at", "title"]);
  assert.equal(articleIdentity(records[1]), articleIdentity(post(1)));
  assert.equal(toggleLocalArticle({ ...post(1), title: "已改名" }, storage), "removed");
  assert.deepEqual(localArticles(storage).map(r => r.id), [2]);
});

test("guests cannot save drafts, hidden or demo content, or silently replace a reused number", () => {
  const storage = browser();
  for (const override of [{ status: "hidden" }, { status: "draft" }, { can_share: false },
    { __demo: true }, { id: 0 }, { created_at: null }]) {
    assert.equal(toggleLocalArticle({ ...post(2), ...override }, storage), "unavailable");
  }
  assert.deepEqual(localArticles(storage), []);
  toggleLocalArticle(post(1), storage);
  assert.equal(toggleLocalArticle({ ...post(1), created_at: "2027-01-02T12:03:04Z" }, storage), "changed");
  assert.equal(localArticles(storage)[0].created_at, post(1).created_at);
});

test("import cleanup does not erase local articles saved again in another tab", () => {
  const storage = browser();
  toggleLocalArticle(post(1), storage);
  toggleLocalArticle(post(2), storage);
  const pending = localArticles(storage);
  storage.setItem(articleBookmarksKey, JSON.stringify([
    { ...pending[0], saved_at: pending[0].saved_at + 1 }, pending[1],
  ]));
  toggleLocalArticle(post(3), storage);
  assert.deepEqual(removeLocalCopies(pending, storage).map(r => r.id), [3, 2]);
  removeLocalCopies(localArticles(storage), storage);
  assert.equal(storage.getItem(articleBookmarksKey), null);
});

test("full or unavailable storage cannot report a successful save", () => {
  const storage = browser();
  for (let i = 1; i <= 100; i++) toggleLocalArticle(post(i), storage);
  assert.equal(toggleLocalArticle(post(101), storage), "full");
  assert.equal(localArticles(storage).length, 100);
  storage.setItem(articleBookmarksKey, "{malformed");
  assert.throws(() => toggleLocalArticle(post(1), storage));
  assert.equal(storage.getItem(articleBookmarksKey), "{malformed");
  assert.throws(() => toggleLocalArticle(post(1), { getItem: () => null, setItem() { throw new Error("Denied"); } }));
});
