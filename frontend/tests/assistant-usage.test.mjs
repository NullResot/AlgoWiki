import assert from "node:assert/strict";
import test from "node:test";
import { assistantUsage } from "../src/utils/assistantUsage.js";

test("missing, empty and completely failed assistant windows stay distinct", () => {
  assert.equal(assistantUsage(null, "last_24h"), null);
  const stats = { last_24h_requests: 0, last_24h_success: 0, last_7d_requests: 3, last_7d_success: 0 };
  assert.equal(assistantUsage(stats, "last_24h").rate, null);
  assert.equal(assistantUsage(stats, "last_7d").rate, "0%");
  assert.deepEqual(assistantUsage(stats, "last_7d").groups, []);
});

test("use each category's own denominator and leave unknown history separate", () => {
  const usage = assistantUsage({
    last_7d_requests: 12, last_7d_success: 11, last_7d_tokens: 510,
    last_7d_direct: 4, last_7d_direct_ms: 142,
    last_7d_model_with_usage: 2, last_7d_model_with_usage_ms: 3000,
    last_7d_clarifications: 2, last_7d_failures: 1, last_7d_unknown: 3,
  }, "last_7d");
  assert.equal(usage.rate, "91.7%");
  assert.equal(usage.tokens, 510);
  assert.equal(usage.groups[0].latency, "36 毫秒");
  assert.equal(usage.groups[1].latency, "1.50 秒");
  assert.deepEqual(usage.groups.map((row) => row.count), [4, 2, 2, 1, 3]);
});
