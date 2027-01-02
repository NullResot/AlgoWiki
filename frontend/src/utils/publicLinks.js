function validId(id) {
  return Number.isSafeInteger(id) && id > 0;
}

// Some older posts repeat their exact title as the first Markdown heading.
// Only remove it in the reader, preserving the source and the edit form.
export function publicBody(item) {
  const text = String(item?.content_md || "");
  const heading = /^(?:[ \t]*\r?\n)* {0,3}#{1,2}[ \t]+([^\r\n]+)\r?\n/.exec(text);
  if (!heading || heading[1].trim() !== item?.title?.trim()) return text;
  const body = text.slice(heading[0].length);
  return body.trim() ? body : text;
}

// Only published data belongs in a link. Never copy the current address bar.
export function articlePath(id, term) {
  if (!validId(id)) return "";
  const path = "/wiki/" + id;
  return term && term.length <= 80 ? path + "?" + new URLSearchParams({ term }) : path;
}

export function contestPath(kind, row) {
  if (!validId(row?.id)) return "";
  const params = new URLSearchParams({ tab: kind });
  if (kind === "practice" && row.source_key) {
    params.set("practice", row.id);
    params.set("source", row.source_key);
  } else if (kind === "calendar") {
    params.set("event", row.id);
  } else if (kind === "schedule") {
    params.set("schedule", row.id);
  } else if (kind === "notice" && row.status === "approved" && row.is_visible && !row.revision_of) {
    params.set("notice", row.id);
  } else if (kind === "tricks" && row.status === "approved") {
    params.set("trick", row.id);
  } else {
    return "";
  }
  return "/competitions?" + params;
}

export function absolutePublicLink(path, origin) {
  if (!path || !origin) return "";
  try {
    const url = new URL(path, origin);
    if (url.origin !== origin || !/^https?:$/.test(url.protocol) || url.username || url.password) return "";
    return url.href;
  } catch {
    return "";
  }
}
