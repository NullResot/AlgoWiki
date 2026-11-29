const SAFE_BASE_ORIGIN = "https://algowiki.invalid";
const CONTROL_CHAR_PATTERN = /[\u0000-\u001F\u007F]/;

function isSafeRelativeHref(raw) {
  if (!raw.startsWith("/")) return false;
  if (raw.startsWith("//") || raw.startsWith("/\\")) return false;
  const pathPart = raw.split(/[?#]/, 1)[0];
  if (pathPart.includes("\\")) return false;
  try {
    const parsed = new URL(raw, SAFE_BASE_ORIGIN);
    if (parsed.origin !== SAFE_BASE_ORIGIN) return false;
    return parsed.pathname.startsWith("/");
  } catch {
    return false;
  }
}

/**
 * Validate and normalize an href value.
 * Only permits `http:`, `https:`, and (when `allowRelative` is true) single-leading-slash
 * relative paths `/...`. Rejects `javascript:`, `data:`, `vbscript:`, `file:`,
 * protocol-relative `//...`, backslash tricks `/\...`, and control characters.
 *
 * @param {unknown} url
 * @param {{ allowRelative?: boolean, allowHash?: boolean }} [options]
 * @returns {string} Sanitized URL string, or `""` when rejected.
 */
export function sanitizeHref(url, { allowRelative = true, allowHash = false } = {}) {
  const raw = String(url ?? "").trim();
  if (!raw || CONTROL_CHAR_PATTERN.test(raw)) {
    return "";
  }

  if (raw.startsWith("#")) {
    return allowHash ? raw : "";
  }

  if (raw.startsWith("/")) {
    if (!allowRelative) return "";
    return isSafeRelativeHref(raw) ? raw : "";
  }

  if (raw.startsWith("\\")) {
    return "";
  }

  if (!/^https?:\/\//i.test(raw)) {
    return "";
  }

  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return "";
    }
    return parsed.href;
  } catch {
    return "";
  }
}

/**
 * Normalize an external web link (allowing bare domains like `example.com` by prefixing
 * `https://`), while strictly enforcing `http:` / `https:` via `sanitizeHref`.
 *
 * @param {unknown} url
 * @returns {string}
 */
export function normalizeExternalHttpUrl(url) {
  const raw = String(url ?? "").trim();
  if (!raw || CONTROL_CHAR_PATTERN.test(raw)) {
    return "";
  }

  if (/^[a-z][a-z\d+\-.]*:/i.test(raw) || raw.startsWith("/") || raw.startsWith("\\")) {
    return sanitizeHref(raw, { allowRelative: false });
  }

  if (/^[a-z\d-]+(\.[a-z\d-]+)+([/?#].*)?$/i.test(raw)) {
    return sanitizeHref(`https://${raw}`, { allowRelative: false });
  }

  return "";
}

/**
 * Validate a same-origin internal route path (must start with a single `/`,
 * never `//`, `/\`, external scheme, or control characters).
 *
 * @param {unknown} value
 * @returns {string}
 */
export function sanitizeInternalPath(value) {
  const raw = String(value ?? "").trim();
  if (!raw || CONTROL_CHAR_PATTERN.test(raw)) {
    return "";
  }
  return isSafeRelativeHref(raw) ? raw : "";
}
