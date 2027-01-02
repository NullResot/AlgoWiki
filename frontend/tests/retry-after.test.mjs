import test from "node:test";
import assert from "node:assert/strict";
import { effectScope } from "vue";
import api from "../src/services/api.js";
import { retrySeconds } from "../src/utils/retryAfter.js";
import { useCooldown } from "../src/composables/useCooldown.js";

const now = Date.parse("2027-01-01T12:00:00.700Z");

test("Retry-After accepts whole seconds and HTTP dates, ignoring malformed and expired values", () => {
  assert.equal(retrySeconds("12"), 12);
  assert.equal(retrySeconds("Fri, 01 Jan 2027 12:00:01 GMT", now), 1);
  assert.equal(retrySeconds("Fri, 01 Jan 2027 11:59:59 GMT", now), 0);
  for (const input of [undefined, "", "0", "-1", "1.5", "1e4", "unavailable", [], 1e20]) {
    assert.equal(retrySeconds(input, now), 0);
  }
});

test("the API provides the same delay to login and search and preserves an explicit body fallback", async () => {
  for (const [url, header, delay] of [
    ["/auth/login/", "18", 18], ["/search/", "7", 7], ["/auth/register-phone-code/", undefined, 12],
  ]) {
    const adapter = async (config) => {
      const response = { status: 429, headers: { "retry-after": header }, data: { retry_after_seconds: 12 } };
      throw Object.assign(new Error("Throttled"), { config, response });
    };
    await assert.rejects(api.request({ url, adapter }), error => {
      assert.equal(error.response.data.retry_after_seconds, delay);
      assert.ok(error.response.data.detail.includes(delay + " 秒"));
      return true;
    });
  }
});

test("hidden tabs catch up immediately and each form keeps its own retry deadline", t => {
  t.mock.timers.enable({ apis: ["Date", "setInterval"], now });
  const scope = effectScope();
  const [login, resend, verify] = scope.run(() => [useCooldown(), useCooldown(), useCooldown()]);
  const limited = { response: { status: 429, data: { retry_after_seconds: 16 } } };
  assert.equal(login.handleError({ response: { ...limited.response, status: 400 } }), false);
  assert.equal(login.handleError({ response: { status: 429 } }), false);
  assert.equal(login.handleError(limited), true);
  resend.start(60);
  assert.equal(login.limited, true);
  assert.equal(resend.limited, false);
  assert.equal(verify.seconds, 0);
  t.mock.timers.tick(1000);
  assert.equal(login.seconds, 15);
  t.mock.timers.setTime(now + 30000);
  t.mock.timers.tick(1000);
  assert.equal(login.seconds, 0);
  assert.equal(login.limited, false);
  assert.equal(resend.seconds, 29);
  assert.equal(verify.handleError(limited), true);
  assert.equal(verify.seconds, 16);
  scope.stop();
  assert.equal(login.handleError(limited), false);
  assert.equal(login.seconds, 0);
});
