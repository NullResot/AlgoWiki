import { strict as assert } from "node:assert";
import test from "node:test";
import { appendSearchPage, searchProblem, withoutDefinition } from "../src/utils/searchResults.js";

test("load more keeps the first page and advances just the selected group", () => {
  const initial = { key: "wiki", results: Array.from({ length: 8 }, (_, index) => ({ id: index + 1, type: "article" })), next_cursor: "article:8" };
  const page = { key: "wiki", results: initial.results.map(item => ({ ...item, id: item.id + 8 })), next_cursor: "article:16" };
  const combined = appendSearchPage(initial, page);
  assert.equal(combined.results.length, 16);
  assert.equal(combined.count, 17);
  assert.equal(combined.count_is_lower_bound, true);
  assert.equal(initial.results.length, 8);
  assert.equal(combined.next_cursor, "article:16");
  assert.throws(() => appendSearchPage(initial, { ...page, key: "admin" }));
  assert.throws(() => appendSearchPage(combined, page));
});

test("the last page preserves different record types sharing the same ID", () => {
  const group = { key: "competitions", results: [{ type: "competition_notice", id: 7 }] };
  const result = appendSearchPage(group, { key: group.key, results: [
    { type: "competition_notice", id: 7, title: "updated" }, { type: "practice_link", id: 7 },
  ] });
  assert.equal(result.count, 2);
  assert.equal(result.next_cursor, null);
  assert.equal(result.count_is_lower_bound, false);
  assert.equal(result.results[0].title, "updated");
});

test("search help distinguishes complex input, rate limiting and retryable errors", () => {
  assert.match(searchProblem(400), /三个关键词/);
  assert.match(searchProblem(429), /片刻/);
  assert.match(searchProblem(503), /重试/);
});

test("an exact glossary answer appears only once even after loading another page", () => {
  const input = { key: "wiki", count: 2, results: [{ url: "/wiki/1" }, { url: "/wiki/10" }] };
  const answer = { kind: "glossary", url: "/wiki/1?term=vp" };
  const filtered = withoutDefinition(input, answer);
  assert.equal(filtered.count, 1);
  assert.deepEqual(filtered.results, [{ url: "/wiki/10" }]);
  assert.equal(input.results.length, 2);
  assert.equal(withoutDefinition(input, null), input);
});

test("a highlighted event only removes a duplicate of that type, preserving pagination and other sources", () => {
  const group = {
    key: "competitions", count: 4, next_cursor: "competition_calendar:3",
    results: [{ type: "competition_calendar", id: 11 }, { type: "practice_link", id: 11 }, { type: "competition_calendar", id: 110 }],
  };
  const result = withoutDefinition(group, { kind: "calendar", events: [{ id: 11 }] });
  assert.deepEqual(result.results, group.results.slice(1));
  assert.equal(result.count, 3);
  assert.equal(result.next_cursor, group.next_cursor);
  assert.equal(group.count, 4);
  assert.equal(withoutDefinition(group, { kind: "calendar", events: [] }), group);
});
