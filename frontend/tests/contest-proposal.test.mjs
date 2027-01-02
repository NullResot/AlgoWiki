import assert from "node:assert/strict";
import test from "node:test";
import { changeContestDate, contestDraft, contestReviewFields, contestSubmission } from "../src/utils/contestProposal.js";

const defaults = { year: 2026, series: "ccpc", stage: "regional" };
const entry = {
  id: 8, year: 2024, short_name: "甲站", series: "icpc", stage: "provincial",
  event_date: "2024-05-03", event_date_text: "2024-05-03", organizer: "承办方",
  practice_links_text: "待补充", official_name: "原始赛名\n原始附注",
  practice_display: { title: "可读标题", note: "", links: [{ label: "公开榜单" }] },
};

test("a new proposal starts with the current filters, an edit keeps the original text", () => {
  const creation = contestSubmission(contestDraft(null, defaults));
  assert.equal(creation.proposed_year, 2026);
  assert.equal(creation.proposed_stage, "regional");
  assert.equal(creation.target_entry, null);
  assert.equal(creation.proposed_event_date, null);
  const edit = contestSubmission(contestDraft(entry, defaults));
  assert.equal(edit.target_entry, 8);
  assert.equal(edit.proposed_short_name, "甲站");
  assert.equal(edit.proposed_official_name, entry.official_name);
  assert.equal(edit.proposed_practice_links_text, "待补充");
  assert.equal(edit.practice_display, undefined);
});

test("editing the date updates a copied date, preserving descriptions and multi-day schedules", () => {
  const edit = contestDraft(entry, defaults);
  changeContestDate(edit, "2024-05-04");
  assert.equal(edit.proposed_event_date_text, "2024-05-04");
  assert.equal(entry.event_date, "2024-05-03");
  edit.proposed_event_date_text = "5 月 3 日至 5 日";
  changeContestDate(edit, "2024-05-05");
  assert.equal(edit.proposed_event_date_text, "5 月 3 日至 5 日");
});

test("the pending comparison highlights edits and deletions, never reconstructs a historical diff", () => {
  const item = {
    ...contestDraft(entry, defaults), status: "pending", current_entry: entry,
    proposed_stage: "regional", proposed_organizer: "", practice_links_text: "新增地址",
  };
  const fields = contestReviewFields(item);
  assert.equal(fields.length, 10);
  assert.deepEqual(fields.filter(f => f.changed).map(f => f.key), ["stage", "organizer", "practice_links_text"]);
  assert.equal(fields.find(f => f.key === "stage").before, "省赛");
  assert.equal(fields.find(f => f.key === "stage").after, "区域赛");
  for (const patch of [{ status: "approved" }, { status: "rejected" }, { current_entry: null }]) {
    const history = contestReviewFields({ ...item, ...patch });
    assert.ok(history.every(row => !row.changed && !row.before));
  }
});
