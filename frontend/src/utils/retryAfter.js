export function retrySeconds(value, now = Date.now()) {
  if (typeof value !== "number" && typeof value !== "string") return 0;
  const raw = String(value).trim();
  if (/^\d+$/.test(raw)) {
    const seconds = Number(raw);
    return Number.isSafeInteger(now + seconds * 1000) ? seconds : 0;
  }
  // HTTP dates begin with a weekday. Date.parse alone also accepts e.g. "-1".
  if (!/^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*[, ]/i.test(raw)) return 0;
  const date = Date.parse(raw);
  return date > now ? Math.ceil((date - now) / 1000) : 0;
}

export function retryAfter(response) {
  return retrySeconds(response?.headers?.["retry-after"]) || retrySeconds(response?.data?.retry_after_seconds);
}
