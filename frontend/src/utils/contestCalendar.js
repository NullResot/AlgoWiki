import { sanitizeHref } from "./url.js";

// Wake for the next visible change instead of waiting another full polling
// interval after a contest starts, ends, or Beijing rolls over to a new day.
export function nextCalendarDelay(events, now) {
  const day = 24 * 60 * 60 * 1000;
  const untilMidnight = day - ((now + 8 * 60 * 60 * 1000) % day);
  let delay = Math.min(60000, untilMidnight);
  for (const event of events || []) {
    for (const value of [event.start_time, event.end_time]) {
      const remaining = Date.parse(value) - now;
      if (remaining > 0 && remaining < delay) delay = remaining;
    }
  }
  return delay;
}

function shanghaiParts(value) {
  if (value == null || value === "") return null;
  const shifted = new Date(new Date(value).getTime() + 8 * 3600 * 1000);
  if (!Number.isFinite(shifted.getTime())) return null;
  const iso = shifted.toISOString();
  return { date: iso.slice(0, 10), clock: iso.slice(11, 16), weekday: "日一二三四五六"[shifted.getUTCDay()] };
}

export function calendarInstant(value) {
  const parts = shanghaiParts(value);
  return parts ? `${parts.date} ${parts.clock}` : "时间待确认";
}

export function calendarRange(event) {
  const start = shanghaiParts(event?.start_time);
  const end = shanghaiParts(event?.end_time);
  if (!start || !end) return calendarInstant(event?.start_time);
  return start.date + " " + start.clock + " – " + (end.date === start.date ? "" : end.date + " ") + end.clock;
}

export function calendarPeriod(event, now = Date.now()) {
  const start = shanghaiParts(event.start_time);
  const end = shanghaiParts(event.end_time);
  if (!start || !end) return { day: "时间待确认", hours: "" };
  const today = shanghaiParts(now);
  const tomorrow = shanghaiParts(new Date(now).getTime() + 86400000);
  const dayName = start.date === today?.date ? "今天"
    : start.date === tomorrow?.date ? "明天" : "周" + start.weekday;
  const shortDate = (part, reference) => part.date.slice(part.date.slice(0, 4) === reference?.date.slice(0, 4) ? 5 : 0).replace(/-/g, "/");
  const endDay = start.date === end.date ? "" : shortDate(end, start) + " ";
  return {
    day: shortDate(start, today) + " " + dayName,
    hours: start.clock + " – " + endDay + end.clock,
  };
}

export function contestTime(value, today) {
  const local = shanghaiParts(value);
  if (!local) return { day: "—", clock: "—" };
  return {
    day: local.date === today ? "今天" : local.date.slice(5).replace("-", "/"),
    clock: local.clock,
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
