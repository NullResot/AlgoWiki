import { sanitizeHref } from "./url.js";

export function contestTime(value, today) {
  const instant = Date.parse(value);
  if (!Number.isFinite(instant)) return { day: "—", clock: "—" };
  const local = new Date(instant + 8 * 3600 * 1000).toISOString();
  return {
    day: local.slice(0, 10) === today ? "今天" : local.slice(5, 10).replace("-", "/"),
    clock: local.slice(11, 16),
  };
}

export function contestUrl(item, now = Date.now()) {
  const id = String(item?.source_id || "").trim();
  if (item?.source_site === "codeforces" && /^\d+$/.test(id)) {
    const path = new Date(item.start_time).getTime() > now ? "contests" : "contest";
    return `https://codeforces.com/${path}/${id}`;
  }
  return sanitizeHref(item?.url, { allowRelative: false });
}

function escapeText(value) {
  return String(value || "").replace(/\\/g, "\\\\")
    .replace(/\r\n?|\n/g, "\\n").replace(/[,;]/g, "\\$&");
}

function timestamp(value) {
  return new Date(value).toISOString().replace(/[-:]/g, "").split(".")[0] + "Z";
}

// Fold at UTF-8 character boundaries (RFC 5545, section 3.1).
function foldLine(line) {
  let size = 0;
  let output = "";
  for (const char of line) {
    const code = char.codePointAt(0);
    const bytes = code < 128 ? 1 : code < 2048 ? 2 : code < 65536 ? 3 : 4;
    if (size + bytes > 75) {
      output += "\r\n ";
      size = 1;
    }
    output += char;
    size += bytes;
  }
  return output;
}

export function calendarFile(item, now = Date.now()) {
  const start = Date.parse(item?.start_time);
  const end = Date.parse(item?.end_time);
  if (!Number.isFinite(start) || !(end > start) || !item?.id) return "";
  const url = contestUrl(item, now);
  return [
    "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AlgoWiki//Contest Schedule//ZH",
    "CALSCALE:GREGORIAN", "BEGIN:VEVENT",
    "UID:contest-" + escapeText(item.id) + "@algowiki.cn",
    "DTSTAMP:" + timestamp(now), "DTSTART:" + timestamp(start), "DTEND:" + timestamp(end),
    "SUMMARY:" + escapeText(item.title),
    "LOCATION:" + escapeText(item.source_site_label || item.source_site),
    ...(url ? ["URL:" + url, "DESCRIPTION:" + escapeText(url)] : []),
    "END:VEVENT", "END:VCALENDAR", "",
  ].map(foldLine).join("\r\n");
}

export function downloadContest(item) {
  const file = calendarFile(item);
  if (!file) return false;
  const url = URL.createObjectURL(new Blob([file], { type: "text/calendar;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "AlgoWiki-" + item.id + ".ics";
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1500);
  return true;
}
