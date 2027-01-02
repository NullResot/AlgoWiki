import assert from "node:assert/strict";
import test from "node:test";
import { changedSettings, handlingLabel, moderationParams } from "../src/utils/moderationActivity.js";

test("only applied decisions are labelled as actually published or rejected", () => {
  assert.equal(handlingLabel({ decision: "approve", status: "skipped" }), "已跳过");
  assert.equal(handlingLabel({ decision: "reject", status: "pending_review" }), "转人工");
  assert.equal(handlingLabel({ decision: "approve", status: "applied" }), "已通过");
  assert.equal(handlingLabel({ decision: "reject", status: "applied" }), "已驳回");
  assert.equal(handlingLabel({ decision: "error", retry_state: "queued" }), "等待重试");
  assert.equal(handlingLabel({ decision: "error", retry_state: "processing" }), "处理中");
  assert.equal(handlingLabel({ decision: "error", status: "pending_review" }), "转人工");
  assert.equal(handlingLabel({ decision: "approve" }), "未生效");
});

test("queue and historical filters reach separate fields and keep pagination", () => {
  const input = { target: "moment", handling: "queued", author: " demo ", decision: "error" };
  assert.deepEqual(moderationParams(input, 3), {
    target_type: "moment", retry_state: "queued", author: "demo", decision: "error", page: 3, page_size: 20,
  });
  assert.deepEqual(moderationParams({ handling: "due" }, 1), { due: "1", page: 1, page_size: 20 });
  assert.equal(moderationParams({ handling: "pending_review" }, 1).status, "pending_review");
});

test("editing one setting does not send the old rules or any untouched model fields", () => {
  const initial = { new_user_strict_days: 0, auto_approve_safe: true, api_key_input: "", rules: ["校队"] };
  assert.deepEqual(changedSettings(initial, { ...initial, rules: ["校队"], auto_approve_safe: false }), {
    auto_approve_safe: false,
  });
  assert.deepEqual(changedSettings({ days: 7 }, { days: 0 }), { days: 0 });
  assert.deepEqual(changedSettings({ rules: ["旧"] }, { rules: [] }), { rules: [] });
});
