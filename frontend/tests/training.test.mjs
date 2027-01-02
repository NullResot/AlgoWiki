import assert from "node:assert/strict";
import test from "node:test";
import { calendarFile, calendarInstant, calendarPeriod, calendarRange, contestTime, contestUrl } from "../src/utils/contestCalendar.js";
import { getShanghaiDateKey } from "../src/features/pulse/pulseState.js";
import { matchesProgress, practiceParams, readPracticeFilters } from "../src/utils/practiceFilters.js";
import {
  lastReading, readGuestProgress, readingKey, readingRoute, rememberArticle,
  localContests, localContestOptions, remainingGuestContests,
  resolveZoneTab, sectionTitle, stageRoute, updateGuestProgress, validProgress, zoneRoute,
} from "../src/utils/training.js";

const practice = { id: 7, source_key: "xian-26", year: 2026, short_name: "西安", unrelated: "ignore", user: { id: 99 } };

test("saving a round never records a verdict, another user or an external link", () => {
  const planned = updateGuestProgress([], practice, "planned");
  assert.deepEqual(planned, [{ id: 7, source_key: "xian-26", year: 2026, short_name: "西安", status: "planned" }]);
  const active = updateGuestProgress(planned, practice, "reviewing");
  assert.equal(active.length, 1);
  assert.equal(matchesProgress(active[0], "active"), true);
  const done = updateGuestProgress(active, practice, "reviewed");
  assert.equal(matchesProgress(done[0], "active"), false);
  assert.equal(matchesProgress(done[0], "reviewed"), true);
  assert.deepEqual(updateGuestProgress(done, practice, ""), []);
  assert.deepEqual(validProgress([{}, null, { ...practice, status: "accepted" }, ...done, ...done]), done);
});

test("importing selected contests keeps unselected, changed, and freshly re-saved records", () => {
  const [first] = updateGuestProgress([], practice, "planned", 123);
  const other = { ...first, id: 8 };
  const replaced = { ...first, source_key: "xian-25" };
  const noSource = { ...first, source_key: "" };
  const current = [first, other, replaced, noSource];
  const options = localContestOptions(current);
  assert.equal(new Set(options.map(row => row.key)).size, 4);
  assert.equal(options[3].disabled, true);
  const confirmed = [{ id: first.id, source_key: first.source_key }];
  assert.deepEqual(remainingGuestContests(current, [first, replaced], confirmed), [other, replaced, noSource]);
  assert.deepEqual(remainingGuestContests(current, [other], confirmed), current);
  const fresh = updateGuestProgress(current, practice, "planned", 124);
  assert.deepEqual(remainingGuestContests(fresh, [first], confirmed), fresh);
  const legacy = updateGuestProgress([], practice, "reviewed");
  assert.deepEqual(remainingGuestContests(legacy, legacy, confirmed), []);
});

test("a failed read cannot be treated as an empty collection when editing", () => {
  assert.throws(() => localContests({ getItem() { throw new Error("blocked"); } }));
  assert.throws(() => localContests({ getItem: () => "invalid" }));
  assert.throws(() => localContests({ getItem: () => "{}" }));
  assert.deepEqual(localContests({ getItem: () => null }), []);
});

test("filters survive a shared URL but a direct round discards unrelated filters", () => {
  const clean = { search: "2026 ICPC", series: "icpc", stage: "regional", year: "2026", progress: "saved", page: "2", has_links: "1" };
  assert.deepEqual(practiceParams(readPracticeFilters(clean)), clean);
  assert.deepEqual(practiceParams(readPracticeFilters({ reference: "standings" })), { reference: "standings" });
  assert.deepEqual(practiceParams(readPracticeFilters({ reference: "report", search: "秦皇岛" })),
    { reference: "report", search: "秦皇岛" });
  assert.deepEqual(practiceParams(readPracticeFilters({ reference: "review", practice: "188" })), { practice: "188" });
  assert.deepEqual(practiceParams(readPracticeFilters({ reference: "links" })), { has_links: "1" });
  assert.deepEqual(practiceParams(readPracticeFilters({ reference: "unrecognized" })), {});
  assert.deepEqual(practiceParams(readPracticeFilters({ ...clean, practice: "23" })), { practice: "23" });
  assert.deepEqual(practiceParams(readPracticeFilters({
    stage: "x", year: "0", progress: "__proto__", search: ["bad"], page: "-2", practice: "1e9",
  })), {});
});

test("built-in pages can be renamed or hidden without producing stale shortcuts", () => {
  const section = { target_type: "builtin", builtin_view: "practice", key: "practice-2027", title: "补题链接" };
  assert.equal(sectionTitle(section), "历年赛事");
  assert.equal(sectionTitle({ ...section, title: "校队训练场" }), "校队训练场");
  assert.equal(zoneRoute([{ ...section, is_visible: false }], "practice"), null);
  assert.equal(zoneRoute([{ ...section, target_type: "page" }], "practice"), null);
  assert.deepEqual(zoneRoute([section], "practice", { practice: 17 }), {
    name: "competitions", query: { practice: 17, tab: "practice-2027" },
  });
});

test("recent reading is scoped by identity and only stores published content", () => {
  const memory = new Map();
  const previous = globalThis.localStorage;
  try {
    globalThis.localStorage = { getItem: (key) => memory.get(key), setItem: (k, v) => memory.set(k, v) };
    const article = { title: "阶段任务", status: "published", id: 1, content_md: "not stored" };
    rememberArticle(null, article, "xcpc-stages");
    rememberArticle(42, { ...article, id: 2, status: "draft" }, "drafts");
    assert.equal(lastReading(42), null);
    assert.doesNotMatch(memory.get(readingKey(null)), /not stored/);
    assert.deepEqual(readingRoute(lastReading(null)), { name: "wiki", query: { article: "1", category: "xcpc-stages" } });
    rememberArticle(42, { ...article, id: 3 });
    assert.deepEqual(readingRoute(lastReading(42)), { name: "article", params: { id: 3 } });
    globalThis.localStorage = { getItem() { throw new Error("disabled"); }, setItem() { throw new Error("disabled"); } };
    assert.doesNotThrow(() => rememberArticle(42, article));
    assert.deepEqual(readGuestProgress(), []);
    assert.equal(lastReading(null), null);
  } finally {
    if (previous === undefined) delete globalThis.localStorage;
    else globalThis.localStorage = previous;
  }
});

test("the same upcoming contest becomes today's at midnight in Shanghai", () => {
  const start = "2027-01-02T12:00:00Z";
  const before = getShanghaiDateKey(new Date("2027-01-01T15:59:59Z"));
  const after = getShanghaiDateKey(new Date("2027-01-01T16:00:00Z"));
  assert.deepEqual(contestTime(start, before), { day: "01/02", clock: "20:00" });
  assert.deepEqual(contestTime(start, after), { day: "今天", clock: "20:00" });
  assert.deepEqual(contestTime("2027-01-01T16:00:00Z", after), { day: "今天", clock: "00:00" });
  assert.deepEqual(contestTime("invalid", after), { day: "—", clock: "—" });
});

test("calendar export keeps instants, escapes user text, folds UTF-8 lines and omits unsafe URLs", () => {
  const event = {
    id: 44, source_site_label: "牛客", title: "组队赛,;\\\r\n" + "训练题".repeat(40),
    start_time: "2026-12-31T23:55:00+08:00", end_time: "2027-01-01T02:00:00+08:00",
    url: "javascript:alert(1)",
  };
  const ics = calendarFile(event, 0);
  assert.ok(ics.startsWith("BEGIN:VCALENDAR\r\n"));
  assert.ok(ics.endsWith("END:VCALENDAR\r\n"));
  assert.ok(ics.includes("DTSTART:20261231T155500Z\r\nDTEND:20261231T180000Z"));
  assert.ok(ics.includes("UID:contest-44@algowiki.cn"));
  assert.ok(ics.replace(/\r\n /g, "").includes("SUMMARY:组队赛\\,\\;\\\\\\n" + "训练题".repeat(40)));
  assert.ok(ics.split("\r\n").every((line) => Buffer.byteLength(line, "utf8") <= 75));
  assert.doesNotMatch(ics, /javascript:/);
  assert.equal(calendarFile({ ...event, start_time: "bad" }), "");
  assert.equal(calendarFile({ ...event, end_time: event.start_time }), "");
});

test("Codeforces opens registration before start and the contest once live", () => {
  const event = { source_site: "codeforces", source_id: "123", start_time: "2027-01-01T00:01:00Z" };
  assert.equal(contestUrl(event, 0), "https://codeforces.com/contests/123");
  assert.equal(contestUrl(event, Date.parse(event.start_time)), "https://codeforces.com/contest/123");
  assert.equal(contestUrl({ ...event, source_id: "bad", url: "//external.invalid" }), "");
});

test("the agenda and full calendar use Beijing time even across local midnight and New Year", () => {
  const now = Date.parse("2026-12-31T12:00:00Z");
  const event = { start_time: "2026-12-31T15:35:00Z", end_time: "2026-12-31T17:35:00Z" };
  assert.deepEqual(calendarPeriod(event, now), { day: "12/31 今天", hours: "23:35 – 2027/01/01 01:35" });
  assert.equal(calendarInstant(event.end_time), "2027-01-01 01:35");
  assert.equal(calendarRange(event), "2026-12-31 23:35 – 2027-01-01 01:35");
  assert.equal(calendarRange({ start_time: "2027-01-02T12:00:00Z", end_time: "2027-01-02T13:40:00Z" }),
    "2027-01-02 20:00 – 21:40");
  assert.equal(calendarRange({ start_time: "2027-01-02T12:00:00Z" }), "2027-01-02 20:00");
  assert.equal(calendarRange(null), "时间待确认");
  const upcoming = { start_time: "2027-01-01T20:00:00+08:00", end_time: "2027-01-01T21:40:00+08:00" };
  assert.deepEqual(calendarPeriod(upcoming, now), { day: "2027/01/01 明天", hours: "20:00 – 21:40" });
  assert.equal(calendarPeriod(upcoming, Date.parse(event.end_time)).day, "01/01 今天");
  assert.equal(calendarPeriod({ ...upcoming, start_time: "bad" }).day, "时间待确认");
  assert.deepEqual(contestTime(null), { day: "—", clock: "—" });
});

test("links preserve the requested level and competition during loading or renames", () => {
  assert.deepEqual(stageRoute([], "start").query, { level: "start" });
  assert.deepEqual(stageRoute([], "basics").query, { level: "basics" });
  assert.deepEqual(stageRoute([{ id: 9, title: "有语法基础", category: "stages" }], "basics").query,
    { category: "stages", article: "9" });
  const sections = [
    { target_type: "builtin", builtin_view: "calendar", key: "calendar" },
    { target_type: "builtin", builtin_view: "practice", key: "exercises" },
  ];
  assert.equal(resolveZoneTab(sections, "archive", { practice: "52" }), "exercises");
  sections[0].key = "online";
  assert.equal(resolveZoneTab(sections, "calendar", { event: "42" }), "online");
  sections[1].is_visible = false;
  assert.equal(resolveZoneTab(sections, "archive", { practice: "52" }), "");
  assert.equal(resolveZoneTab(sections, "practice"), "");
});
