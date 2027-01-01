import { sanitizeInternalPath } from "./url.js";

function pad2(value) {
  return String(value).padStart(2, "0");
}

export function formatDateTime(value, fallback = "-") {
  if (!value) return fallback;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())} ${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
}

export function formatDate(value, fallback = "-") {
  if (!value) return fallback;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
}

export function formatDurationZh(startValue, endValue) {
  if (!startValue || !endValue) return "-";
  const startMs = new Date(startValue).getTime();
  const endMs = new Date(endValue).getTime();
  if (!Number.isFinite(startMs) || !Number.isFinite(endMs) || endMs <= startMs) {
    return "-";
  }
  const totalMinutes = Math.round((endMs - startMs) / 60000);
  const days = Math.floor(totalMinutes / (24 * 60));
  const hours = Math.floor((totalMinutes % (24 * 60)) / 60);
  const minutes = totalMinutes % 60;
  const parts = [];
  if (days > 0) parts.push(`${days}天`);
  if (hours > 0) parts.push(`${hours}小时`);
  if (minutes > 0 || parts.length === 0) parts.push(`${minutes}分钟`);
  return parts.join(" ");
}

const fieldLabels = {
  username: "用户名", password: "密码", current_password: "当前密码", new_password: "新密码",
  confirm_password: "确认密码", email: "邮箱", phone_number: "手机号", phone_country_code: "手机号",
  code: "验证码", verify_code: "验证码", ticket_token: "验证码", school_name: "学校",
  avatar_image: "头像", avatar_url: "头像", bio: "个人简介", image: "图片", file: "文件",
  title: "标题", content_md: "正文", summary: "摘要", body: "内容", content: "内容",
  category: "分类", slug: "地址", url: "链接", practice_links: "题库链接",
  short_name: "赛站简称", official_name: "赛事全名", year: "年份", reason: "原因",
  review_note: "审核说明", label: "名称", base_url: "服务地址", model: "模型", api_key: "密钥",
};

const commonMessages = new Map([
  ["This field is required.", "请填写此项。"],
  ["This field may not be blank.", "请填写此项。"],
  ["This field may not be null.", "请填写此项。"],
  ["Enter a valid email address.", "请检查邮箱格式。"],
  ["Enter a valid URL.", "请填写完整的网址。"],
  ["A valid integer is required.", "请输入整数。"],
  ["Not found.", "内容不存在或已被移除。"],
  ["Authentication credentials were not provided.", "请先登录。"],
  ["Invalid token.", "登录已失效，请重新登录。"],
  ["Invalid username or password.", "账号或密码不正确。请核对输入，未验证的邮箱不能用于登录。"],
  ["This account is disabled.", "此账号已停用，请联系管理员。"],
  ["This account has been banned.", "此账号已被封禁。"],
  ["Current password is incorrect.", "当前密码不正确。"],
  ["Current email is already verified.", "当前邮箱已经验证。"],
  ["This email is already in use.", "此邮箱已被使用，请换一个。"],
  ["Verification code is incorrect.", "验证码有误，请核对后重试。"],
  ["Verification code is invalid.", "验证码无效，请重新发送。"],
  ["This verification code has already been used.", "验证码已使用，请重新发送。"],
  ["This verification session has already been used.", "验证码已使用，请重新发送。"],
  ["Verification code expired. Please request a new one.", "验证码已过期，请重新发送。"],
  ["Too many incorrect attempts. Please request a new verification code.", "验证码错误次数过多，请重新发送。"],
  ["The two new passwords do not match.", "两次填写的新密码不一致。"],
  ["Cannot reuse recent password.", "请设置与近期使用过的密码不同的新密码。"],
  ["You do not have permission to perform this action.", "当前账号没有操作权限。"],
]);

// Do not turn request identifiers, retry metadata, internal error codes or nested
// objects into UI text. DRF uses a list for an invalid verification-code field.
export function extractApiError(error, fallback = "操作失败，请稍后重试", translate = (text) => text) {
  const payload = error?.response?.data;
  if (!payload) return String(error?.message || "").trim() || fallback;
  const message = (value) => {
    if (typeof value !== "string") return "";
    const text = value.trim();
    if (!text || /^\s*<(?:!doctype|html|body)\b/i.test(text)) return "";
    const limit = /^Ensure this field has no more than (\d+) characters\.$/.exec(text);
    if (limit) return "最多填写 " + limit[1] + " 个字符。";
    const localized = translate(text);
    return localized && localized !== text ? localized : commonMessages.get(text) || text;
  };
  const asText = (value) => Array.isArray(value)
    ? value.map(message).filter(Boolean).join("；")
    : message(value);
  if (typeof payload === "string" || Array.isArray(payload)) return asText(payload) || fallback;
  const detail = asText(payload.detail) || asText(payload.message);
  if (detail) return detail;
  const parts = new Set();
  for (const [key, value] of Object.entries(payload)) {
    if (["request_id", "retry_after_seconds", "trace_id", "status", "error_code"].includes(key)) continue;
    if (key === "code" && !Array.isArray(value)) continue;
    const text = asText(value);
    if (!text) continue;
    const label = Object.prototype.hasOwnProperty.call(fieldLabels, key) ? fieldLabels[key] : "";
    parts.add(label && !text.includes(label) ? "「" + label + "」" + text : text);
  }
  return [...parts].join("；") || fallback;
}

export function resolveSafeRedirect(raw) {
  const value = sanitizeInternalPath(raw);
  if (!value) {
    return null;
  }
  if (/^\/auth(?:[/?#]|$)/.test(value)) {
    return null;
  }
  return value;
}

export function maskContactPreview(value) {
  const text = String(value || "").trim();
  if (!text) return "-";
  if (text.includes("@")) {
    const [local, domain] = text.split("@", 2);
    if (!domain) return "***";
    const visible = local.length <= 2 ? local.slice(0, 1) : `${local.slice(0, 2)}***`;
    return `${visible}@${domain}`;
  }
  const digits = text.replace(/\s+/g, "");
  if (digits.length >= 7) {
    return `${digits.slice(0, 3)}****${digits.slice(-4)}`;
  }
  if (digits.length >= 3) {
    return `${digits.slice(0, 1)}***${digits.slice(-1)}`;
  }
  return "***";
}
