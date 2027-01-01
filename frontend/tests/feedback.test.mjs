import test from "node:test";
import assert from "node:assert/strict";
import { extractApiError } from "../src/utils/format.js";
import api from "../src/services/api.js";

const feedback = (data) => extractApiError({ response: { data } }, "请重试。");

test("upload feedback gives the field and wait time without diagnostic metadata", () => {
  assert.equal(feedback({
    avatar_image: ["上传过于频繁，请等待 4 秒后再试。"],
    request_id: "trace-should-stay-in-logs", retry_after_seconds: 4, code: "RATE_LIMITED",
  }), "「头像」上传过于频繁，请等待 4 秒后再试。");
  assert.equal(feedback({ avatar_image: ["头像图片损坏或无法处理。"] }), "头像图片损坏或无法处理。");
  assert.equal(feedback({ field_x: [{ id: "internal" }], trace_id: "hidden", code: "UPLOAD_INTERNAL" }), "请重试。");
});

test("show Chinese field names, preserve authentication translations, and handle invalid codes", () => {
  const payload = { code: ["Verification code expired."], ticket_token: ["Verification code expired."] };
  assert.equal(extractApiError({ response: { data: payload } }, "", () => "验证码已过期。"), "验证码已过期。");
  assert.equal(feedback({ code: ["This field is required."] }), "「验证码」请填写此项。");
  assert.equal(feedback({ school_name: ["Ensure this field has no more than 120 characters."] }), "「学校」最多填写 120 个字符。");
  assert.equal(feedback({ detail: "Not found." }), "内容不存在或已被移除。");
  assert.equal(feedback({ email: ["Enter a valid email address."] }), "请检查邮箱格式。");
});

test("prefer a public service message and provide a fallback for empty responses", () => {
  assert.equal(feedback({ detail: "请 5 秒后重试。", code: "WAIT", user: "ignored" }), "请 5 秒后重试。");
  assert.equal(feedback({ non_field_errors: ["不能重复提交。"] }), "不能重复提交。");
  assert.equal(feedback({ detail: null, message: "请重新选择比赛。" }), "请重新选择比赛。");
  assert.equal(feedback("<!doctype html><body>502</body>"), "请重试。");
  assert.equal(feedback(["网络较慢。", { other: "info" }]), "网络较慢。");
  assert.equal(feedback({ request_id: "trace" }), "请重试。");
});

test("registration can suggest leaving an optional email blank without changing other forms", () => {
  const error = { response: { data: { email: ["This email is already in use."] } } };
  assert.equal(extractApiError(error, "", () => "此邮箱已被使用，可以留空。"), "此邮箱已被使用，可以留空。");
  assert.equal(extractApiError(error), "此邮箱已被使用，请换一个。");
});

test("upload cooldown details survive the Axios interceptor while unmarked 429s stay generic", async () => {
  const detail = "上传过于频繁，请等待 24 秒后再试。";
  for (const code of ["image_upload_limited", "unknown"]) {
    const adapter = async (config) => {
      const error = new Error("Throttled");
      error.config = config;
      error.response = { status: 429, headers: { "retry-after": "24" }, data: { code, detail } };
      throw error;
    };
    await assert.rejects(api.post("/uploads/image/", {}, { adapter }), (error) => {
      const message = extractApiError(error);
      assert.equal(message, code === "image_upload_limited" ? detail : "操作过于频繁，请在 24 秒后重试。");
      assert.equal(error.response.data.retry_after_seconds, 24);
      return true;
    });
  }
});
