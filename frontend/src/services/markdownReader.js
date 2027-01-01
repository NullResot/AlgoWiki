import { createMarkdownRenderer } from "./markdownCore.js";

// Match all delimiters supported by our texmath configuration, and both kinds
// of fenced code blocks. False positives only add a download.
export function markdownFeatures(content) {
  const text = String(content || "");
  return {
    math: /\$|\\(?:\[|\(|begin\{)/.test(text),
    code: /\x60{3}|~{3}/.test(text),
  };
}

// At most four parser instances. Never cache a user's text, HTML or answers.
const parsers = new Map();
const plain = createMarkdownRenderer();
export async function readerFor(...fields) {
  const features = fields.map(markdownFeatures);
  const math = features.some((entry) => entry.math);
  const code = features.some((entry) => entry.code);
  if (!math && !code) return plain;
  const key = (math ? "math" : "") + (code ? "code" : "");
  if (!parsers.has(key)) {
    const pending = Promise.all([
      code ? import("highlight.js/lib/common") : null,
      math ? import("./markdownMath.js") : null,
    ]).then(([highlight, tex]) => createMarkdownRenderer(highlight?.default, tex?.enableMath))
      .catch(() => {
        // Keep the sanitized body legible when an optional chunk is unavailable.
        parsers.delete(key);
        return { ...plain, degraded: true };
      });
    parsers.set(key, pending);
  }
  return parsers.get(key);
}
