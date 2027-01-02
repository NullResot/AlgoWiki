import assert from "node:assert/strict";
import test from "node:test";
import { readCalendarPages, finishedCount } from "../src/services/calendarReader.js";
import { nextCalendarDelay } from "../src/utils/contestCalendar.js";

test("calendar waits for the earliest contest boundary or midnight in Beijing", () => {
  const start = Date.parse("2027-01-02T12:00:00Z");
  const events = [
    { start_time: "invalid", end_time: null },
    { start_time: "2027-01-02T12:00:00Z", end_time: "2027-01-02T12:00:13Z" },
  ];
  assert.equal(nextCalendarDelay(events, start - 1230), 1230);
  assert.equal(nextCalendarDelay(events, start), 13000);
  assert.equal(nextCalendarDelay(events, start + 13000), 60000);
  assert.equal(nextCalendarDelay(events, Date.parse("2027-01-02T15:59:59.930Z")), 70);
  assert.equal(nextCalendarDelay([], Date.parse("2027-01-02T16:00:00Z")), 60000);
});

test("first calendar request includes counts for hidden events across all pages", async () => {
  const calls = [];
  const calendar = { count: 6, sources: [{ key: "a", count: 4 }, { key: "b", count: 2 }] };
  const result = await readCalendarPages(async (params) => {
    calls.push(params);
    return params.page === 1
      ? { calendar, results: [{ id: 5 }], next: "/api/competition-calendar/?page=2" }
      : { results: [{ id: 5 }, { id: 6 }], next: null };
  }, false);
  assert.deepEqual(calls.map(p => [p.page, p.view]), [[1, "agenda"], [2, "agenda"]]);
  assert.deepEqual(result.rows.map(row => row.id), [5, 6]);
  assert.equal(result.calendar, calendar);
  assert.equal(result.complete, false);
  assert.equal(finishedCount(calendar.sources, ["a", "b"], 2, 0), 4);
  assert.equal(finishedCount(calendar.sources, ["a"], 1, 0), 3);
  assert.equal(finishedCount(calendar.sources, ["b"], 0, 0), 2);
  assert.equal(finishedCount(calendar.sources, ["a", "b"], 1, 1), 5);
});

test("history requests stay explicit and older servers returning every event remain usable", async () => {
  const current = await readCalendarPages(async ({ view }) => {
    assert.equal(view, "reader");
    return { calendar: { count: 1 }, results: [{ id: 7 }] };
  }, true);
  assert.equal(current.complete, true);
  const old = await readCalendarPages(async () => ({
    results: [{ id: 1, last_synced_at: "2027-01-02T12:35:00Z" }, { id: 2 }],
  }), false);
  assert.equal(old.complete, true);
  assert.equal(old.calendar.count, 2);
  assert.equal(old.calendar.latest_sync_at, "2027-01-02T12:35:00.000Z");
  const pastOnly = await readCalendarPages(async () => ({ calendar: { count: 33 }, results: [] }), false);
  assert.equal(pastOnly.complete, false);
});

test("invalid calendar pagination cannot replace the complete list with a partial result", async () => {
  for (const next of ["/?page=1", "/?page=abc", "/?page=-1", "/?page=1.5", "/"]) {
    await assert.rejects(readCalendarPages(async () => ({ next, results: [{ id: 1 }] }), true));
  }
  await assert.rejects(readCalendarPages(async () => ({}), true));
});
