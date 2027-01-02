import DOMPurify from "dompurify";
import MarkdownIt from "markdown-it";

import { sanitizeHref, sanitizeInternalPath } from "../utils/url.js";

const SAFE_RASTER_DATA_IMAGE_PATTERN = /^data:image\/(?:png|jpe?g|gif|webp|avif);base64,[a-z0-9+/=\s]+$/i;
const SAFE_BLOB_URL_PATTERN = /^blob:https?:\/\/[^\s]+$/i;
const CONTROL_CHAR_PATTERN = /[\u0000-\u001F\u007F]/;
const imageSizes = typeof __WIKI_IMAGE_SIZES__ === "undefined" ? {} : __WIKI_IMAGE_SIZES__;

function normalizeImageSrc(src) {
  const value = String(src || "").trim();
  if (!value || CONTROL_CHAR_PATTERN.test(value)) return "";

  if (SAFE_RASTER_DATA_IMAGE_PATTERN.test(value) || SAFE_BLOB_URL_PATTERN.test(value)) {
    return value;
  }

  // Convert markdown relative assets paths to a stable public directory.
  if (/^(?:\.\/|\/)?assets\//i.test(value)) {
    const normalized = `/${value.replace(/^(?:\.\/|\/)?assets\//i, "wiki-assets/")}`;
    return sanitizeInternalPath(normalized);
  }

  if (/^wiki-assets\//i.test(value)) {
    return sanitizeInternalPath(`/${value}`);
  }

  return sanitizeHref(value, { allowRelative: true });
}

function normalizeLinkHref(href) {
  const value = String(href || "").trim();
  if (!value || CONTROL_CHAR_PATTERN.test(value)) return "";

  // Keep valid hash anchors as-is.
  if (value.startsWith("#")) {
    return value;
  }

  // Keep relative paths like ./foo or ../foo without backslash tricks.
  if (value.startsWith("./") || value.startsWith("../")) {
    return value.includes("\\") ? "" : value;
  }

  // Single-leading-slash relative path (rejects //evil.com and /\evil.com).
  if (value.startsWith("/")) {
    return sanitizeInternalPath(value);
  }

  // Allow safe mailto links explicitly.
  if (/^mailto:/i.test(value)) {
    return /^mailto:[^\s<>"]+$/i.test(value) ? value : "";
  }

  // Explicit protocol must pass strict http/https validation.
  if (/^[a-z][a-z\d+\-.]*:/i.test(value)) {
    return sanitizeHref(value, { allowRelative: false });
  }

  // Support markdown links like [baidu](www.baidu.com) and [x](baidu.com).
  if (/^www\./i.test(value) || /^[a-z\d-]+(\.[a-z\d-]+)+([/?#].*)?$/i.test(value)) {
    return sanitizeHref(`https://${value}`, { allowRelative: false });
  }

  return "";
}

// linkify-it can consume an entire Chinese sentence after a URL, including
// the next URL. Shorten only its raw matches, before markdown-it advances
// the source cursor. Never reinterpret authored links or encoded punctuation.
function separateLinkProse(linkify) {
  const normalize = linkify.normalize.bind(linkify);
  const pairs = new Map([["（", "）"], ["【", "】"], ["《", "》"], ["「", "」"], ["“", "”"]]);
  linkify.normalize = (match) => {
    if (["", "http:", "https:"].includes(match.schema)) {
      const raw = match.raw;
      const closing = [];
      for (let i = raw.search(/[（）【】《》「」“”，。、；：！？]/); i >= 0 && i < raw.length; i++) {
        const char = raw[i];
        if (pairs.has(char)) {
          closing.push(pairs.get(char));
        } else if (closing.length) {
          if (closing[closing.length - 1] === char) closing.pop();
        } else if (/[）】》」”，。、；：！？]/.test(char)) {
          match.raw = match.text = match.url = raw.slice(0, i);
          match.lastIndex = match.index + i;
          break;
        }
      }
    }
    normalize(match);
  };
}

// Both the editor and the on-demand reader use these same normalization and
// sanitization rules. Optional libraries can only affect parsing.
export function createMarkdownRenderer(hljs, enableMath) {
  const md = new MarkdownIt({
    html: true,
    linkify: true,
    breaks: true,
    highlight: (str, lang) => {
      const normalizedLang = String(lang || "").trim().toLowerCase();
      if (normalizedLang && hljs?.getLanguage(normalizedLang)) {
        return `<pre data-language="${md.utils.escapeHtml(normalizedLang)}"><code class=\"hljs language-${md.utils.escapeHtml(normalizedLang)}\">${hljs.highlight(str, { language: normalizedLang }).value}</code></pre>`;
      }
      return `<pre data-language="text"><code class=\"hljs language-text\">${md.utils.escapeHtml(str)}</code></pre>`;
    },
  });
  separateLinkProse(md.linkify);
  if (enableMath) enableMath(md);

  const defaultImageRenderer =
    md.renderer.rules.image ||
    ((tokens, idx, options, _env, self) => self.renderToken(tokens, idx, options));

  md.renderer.rules.image = (tokens, idx, options, env, self) => {
    const token = tokens[idx];
    const srcIndex = token.attrIndex("src");
    if (srcIndex >= 0) {
      const src = token.attrs[srcIndex][1];
      token.attrs[srcIndex][1] = normalizeImageSrc(src);
    }
    return defaultImageRenderer(tokens, idx, options, env, self);
  };

  const defaultLinkOpenRenderer =
    md.renderer.rules.link_open ||
    ((tokens, idx, options, _env, self) => self.renderToken(tokens, idx, options));

  md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
    const token = tokens[idx];
    const hrefIndex = token.attrIndex("href");
    if (hrefIndex >= 0) {
      const safeHref = normalizeLinkHref(token.attrs[hrefIndex][1]);
      if (safeHref) {
        token.attrs[hrefIndex][1] = safeHref;
      } else {
        token.attrs.splice(hrefIndex, 1);
      }
    }

    if (token.attrIndex("target") < 0) {
      token.attrPush(["target", "_blank"]);
    } else {
      token.attrs[token.attrIndex("target")][1] = "_blank";
    }
    if (token.attrIndex("rel") < 0) {
      token.attrPush(["rel", "noopener noreferrer"]);
    } else {
      token.attrs[token.attrIndex("rel")][1] = "noopener noreferrer";
    }

    return defaultLinkOpenRenderer(tokens, idx, options, env, self);
  };

  return {
    renderMarkdown: (content) => render(md, content, false),
    renderInlineMarkdown: (content) => render(md, content, true),
  };
}

const DANGEROUS_CSS_VALUE_PATTERN =
  /url\s*\(|expression\s*\(|@import|javascript:|vbscript:|behavior\s*:|-moz-binding|[<>]|\\|var\s*\(|attr\s*\(/i;
const SAFE_LENGTH_TOKEN_PATTERN = /^(?:0|[+-]?(?:\d+\.?\d*|\.\d+)(?:em|ex|px|pt|rem|%|ch))$/i;
const SAFE_COLOR_VALUE_PATTERN =
  /^(?:transparent|currentcolor|[a-z]{3,20}|#[0-9a-f]{3}|#[0-9a-f]{4}|#[0-9a-f]{6}|#[0-9a-f]{8}|rgba?\(\s*\d{1,3}%?\s*(?:,\s*\d{1,3}%?\s*){2}(?:,\s*(?:0|1|0?\.\d+|\d{1,3}%)\s*)?\))$/i;
const SAFE_BORDER_STYLE_PATTERN = /^(?:solid|dashed|dotted|double|none)$/i;
const SAFE_TEXT_ALIGN_PATTERN = /^(?:left|right|center|justify|start|end)$/i;
const SAFE_VERTICAL_ALIGN_KEYWORDS = new Set([
  "baseline",
  "middle",
  "top",
  "bottom",
  "sub",
  "super",
  "text-top",
  "text-bottom",
]);
const KATEX_LENGTH_PROPERTIES = new Set([
  "height",
  "min-height",
  "max-height",
  "width",
  "min-width",
  "max-width",
  "top",
  "bottom",
  "left",
  "right",
  "margin",
  "margin-top",
  "margin-right",
  "margin-bottom",
  "margin-left",
  "padding",
  "padding-top",
  "padding-right",
  "padding-bottom",
  "padding-left",
  "border-width",
  "border-top-width",
  "border-right-width",
  "border-bottom-width",
  "border-left-width",
  "font-size",
  "vertical-align",
]);
const KATEX_COLOR_PROPERTIES = new Set([
  "color",
  "background-color",
  "border-color",
  "border-top-color",
  "border-right-color",
  "border-bottom-color",
  "border-left-color",
]);
const KATEX_BORDER_SHORTHAND_PROPERTIES = new Set([
  "border",
  "border-top",
  "border-right",
  "border-bottom",
  "border-left",
]);
const KATEX_ALLOWED_STYLE_TAGS = new Set([
  "SPAN",
  "SVG",
  "PATH",
  "LINE",
  "RECT",
  "G",
  "MATH",
  "MROW",
  "MI",
  "MO",
  "MN",
  "MSPACE",
  "MSTYLE",
  "MPADDED",
]);
const SVG_NAMESPACE = "http://www.w3.org/2000/svg";

function isSafeLengthList(prop, value) {
  const tokens = value.split(/\s+/).filter(Boolean);
  if (!tokens.length || tokens.length > 4) return false;
  return tokens.every((token) => {
    if (SAFE_LENGTH_TOKEN_PATTERN.test(token)) return true;
    const lower = token.toLowerCase();
    if (prop === "vertical-align" && SAFE_VERTICAL_ALIGN_KEYWORDS.has(lower)) {
      return true;
    }
    if ((prop === "width" || prop === "height" || prop.startsWith("margin")) && lower === "auto") {
      return true;
    }
    return false;
  });
}

function isSafeBorderShorthand(value) {
  const tokens = value.split(/\s+/).filter(Boolean);
  if (!tokens.length || tokens.length > 3) return false;
  return tokens.every(
    (token) =>
      SAFE_LENGTH_TOKEN_PATTERN.test(token) ||
      SAFE_BORDER_STYLE_PATTERN.test(token) ||
      SAFE_COLOR_VALUE_PATTERN.test(token),
  );
}

function sanitizeInlineStyle(rawStyle, node) {
  const text = String(rawStyle || "").trim();
  if (!text || CONTROL_CHAR_PATTERN.test(text)) {
    return "";
  }

  const tagName = String(node?.tagName || "").toUpperCase();
  const isTableCell = tagName === "TH" || tagName === "TD";
  const isKatexNode =
    KATEX_ALLOWED_STYLE_TAGS.has(tagName) &&
    Boolean(node?.closest?.(".katex, .katex-display, .katex-html, .katex-mathml"));

  if (!isKatexNode && !isTableCell) {
    return "";
  }

  const kept = [];
  for (const part of text.split(";")) {
    const colonIndex = part.indexOf(":");
    if (colonIndex <= 0) continue;
    const prop = part.slice(0, colonIndex).trim().toLowerCase();
    const val = part.slice(colonIndex + 1).trim();
    if (!prop || !val) continue;
    if (DANGEROUS_CSS_VALUE_PATTERN.test(val)) continue;
    if (val.includes("!important")) continue;

    if (isTableCell && !isKatexNode) {
      if (prop === "text-align" && SAFE_TEXT_ALIGN_PATTERN.test(val)) {
        kept.push(`${prop}:${val.toLowerCase()}`);
      }
      continue;
    }

    if (prop === "position") {
      if (val.toLowerCase() === "relative") {
        kept.push("position:relative");
      }
      continue;
    }
    if (prop === "border-style") {
      if (SAFE_BORDER_STYLE_PATTERN.test(val)) {
        kept.push(`${prop}:${val.toLowerCase()}`);
      }
      continue;
    }
    if (prop === "text-align") {
      if (SAFE_TEXT_ALIGN_PATTERN.test(val)) {
        kept.push(`${prop}:${val.toLowerCase()}`);
      }
      continue;
    }
    if (KATEX_COLOR_PROPERTIES.has(prop)) {
      if (SAFE_COLOR_VALUE_PATTERN.test(val)) {
        kept.push(`${prop}:${val}`);
      }
      continue;
    }
    if (KATEX_BORDER_SHORTHAND_PROPERTIES.has(prop)) {
      if (isSafeBorderShorthand(val)) {
        kept.push(`${prop}:${val}`);
      }
      continue;
    }
    if (KATEX_LENGTH_PROPERTIES.has(prop)) {
      if (isSafeLengthList(prop, val)) {
        kept.push(`${prop}:${val}`);
      }
    }
  }

  return kept.join(";");
}

const markdownSanitizeConfig = {
  USE_PROFILES: { html: true, mathMl: true, svg: true },
  SANITIZE_NAMED_PROPS: true,
  ADD_ATTR: ["style", "target", "rel", "loading", "decoding"],
  FORBID_TAGS: [
    "script",
    "style",
    "iframe",
    "object",
    "embed",
    "form",
    "input",
    "button",
    "textarea",
    "select",
    "option",
    "base",
    "meta",
    "link",
    "foreignobject",
    "animate",
    "animatemotion",
    "animatetransform",
    "set",
    "mpath",
    "discard",
    "use",
    "image",
    "feimage",
    "handler",
    "listener",
    "tref",
  ],
  FORBID_ATTR: ["xlink:href"],
};

const purifierInstances = new WeakMap();
let defaultPurifierHooked = false;

function attachSecurityHooks(purifier) {
  purifier.addHook("afterSanitizeAttributes", (node) => {
    if (!node || typeof node.getAttribute !== "function") return;

    if (node.namespaceURI === SVG_NAMESPACE) {
      const svgTag = String(node.tagName || "").toLowerCase();
      if (svgTag === "a" || svgTag === "use" || svgTag === "foreignobject") {
        node.remove?.();
        return;
      }
      node.removeAttribute("href");
      node.removeAttribute("xlink:href");
      node.removeAttribute("src");
      node.removeAttribute("action");
      node.removeAttribute("formaction");
    }

    if (node.hasAttribute?.("style")) {
      const sanitizedStyle = sanitizeInlineStyle(node.getAttribute("style"), node);
      if (sanitizedStyle) {
        node.setAttribute("style", sanitizedStyle);
      } else {
        node.removeAttribute("style");
      }
    }
  });
}

function getPurifier() {
  if (typeof window === "undefined") {
    return null;
  }

  if (DOMPurify?.isSupported && typeof DOMPurify.sanitize === "function") {
    if (!defaultPurifierHooked) {
      attachSecurityHooks(DOMPurify);
      defaultPurifierHooked = true;
    }
    return DOMPurify;
  }

  if (typeof DOMPurify === "function") {
    let instance = purifierInstances.get(window);
    if (!instance) {
      instance = DOMPurify(window);
      if (!instance?.isSupported || typeof instance.sanitize !== "function") {
        return null;
      }
      attachSecurityHooks(instance);
      purifierInstances.set(window, instance);
    }
    return instance;
  }

  return null;
}

function isEscapedDollar(source, index) {
  let slashCount = 0;
  for (let cursor = index - 1; cursor >= 0 && source[cursor] === "\\"; cursor -= 1) {
    slashCount += 1;
  }
  return slashCount % 2 === 1;
}

// KaTeX supports switching back to math inside \text{...}. The Markdown
// dollar parser stops at the first inner $, so pass this balanced single-line
// form through the existing \( ... \) rule. Code has already been set aside.
const TEXT_WITH_MATH = /\$[ \t]*(\\text\{(?:[^$\\{}\r\n]|\\.)*(?:\$(?:[^$\\\r\n]|\\.)+\$(?:[^$\\{}\r\n]|\\.)*)+\})[ \t]*\$/y;

function normalizeLatexWhitespaceInSegment(segment) {
  let result = "";
  let index = 0;

  while (index < segment.length) {
    if (segment[index] !== "$" || isEscapedDollar(segment, index)) {
      result += segment[index];
      index += 1;
      continue;
    }

    const delimiterLength = segment[index + 1] === "$" && !isEscapedDollar(segment, index + 1) ? 2 : 1;
    if (delimiterLength === 1 && !/[\d\\]/.test(segment[index - 1] || "")) {
      TEXT_WITH_MATH.lastIndex = index;
      const text = TEXT_WITH_MATH.exec(segment);
      if (text && !text[1].includes("\\)") && !/\d/.test(segment[TEXT_WITH_MATH.lastIndex] || "")) {
        result += "\\(" + text[1] + "\\)";
        index = TEXT_WITH_MATH.lastIndex;
        continue;
      }
    }
    let closingIndex = -1;
    let cursor = index + delimiterLength;

    while (cursor < segment.length) {
      if (segment[cursor] !== "$" || isEscapedDollar(segment, cursor)) {
        cursor += 1;
        continue;
      }

      const currentDelimiterLength =
        segment[cursor + 1] === "$" && !isEscapedDollar(segment, cursor + 1) ? 2 : 1;
      if (currentDelimiterLength !== delimiterLength) {
        cursor += currentDelimiterLength;
        continue;
      }

      closingIndex = cursor;
      break;
    }

    if (closingIndex < 0) {
      result += segment[index];
      index += 1;
      continue;
    }

    const inner = segment.slice(index + delimiterLength, closingIndex);
    if (delimiterLength === 1 && inner.includes("\n")) {
      result += segment.slice(index, closingIndex + delimiterLength);
      index = closingIndex + delimiterLength;
      continue;
    }

    const normalizedInner = inner.replace(/^[ \t]+/, "").replace(/[ \t]+$/, "");
    result += "$".repeat(delimiterLength) + normalizedInner + "$".repeat(delimiterLength);
    index = closingIndex + delimiterLength;
  }

  return result;
}

function normalizeLatexWhitespace(content) {
  const source = String(content || "");
  const protectedCodePattern = /(```[\s\S]*?```|~~~[\s\S]*?~~~|`[^`\n]*`)/g;
  let result = "";
  let lastIndex = 0;
  let match = protectedCodePattern.exec(source);

  while (match) {
    result += normalizeLatexWhitespaceInSegment(source.slice(lastIndex, match.index));
    result += match[0];
    lastIndex = match.index + match[0].length;
    match = protectedCodePattern.exec(source);
  }

  result += normalizeLatexWhitespaceInSegment(source.slice(lastIndex));
  return result;
}

function normalizeRenderedHtml(html) {
  if (typeof DOMParser === "undefined") {
    return html;
  }

  const parser = new DOMParser();
  const doc = parser.parseFromString(`<div data-md-root="1">${html}</div>`, "text/html");
  const root = doc.querySelector("[data-md-root='1']");
  if (!root) {
    return html;
  }

  root.querySelectorAll("img").forEach((node) => {
    const src = node.getAttribute("src");
    if (src) {
      const normalizedSrc = normalizeImageSrc(src);
      if (normalizedSrc) {
        node.setAttribute("src", normalizedSrc);
        const size = imageSizes[normalizedSrc];
        if (Array.isArray(size) && !node.hasAttribute("width") && !node.hasAttribute("height")) {
          node.setAttribute("width", String(size[0]));
          node.setAttribute("height", String(size[1]));
        }
      } else {
        node.removeAttribute("src");
      }
    }
    if (!node.getAttribute("loading")) {
      node.setAttribute("loading", "lazy");
    }
    if (!node.getAttribute("decoding")) {
      node.setAttribute("decoding", "async");
    }
  });

  root.querySelectorAll("a").forEach((node) => {
    const href = node.getAttribute("href");
    if (href) {
      const normalizedHref = normalizeLinkHref(href);
      if (normalizedHref) {
        node.setAttribute("href", normalizedHref);
      } else {
        node.removeAttribute("href");
      }
    }
    node.setAttribute("target", "_blank");
    node.setAttribute("rel", "noopener noreferrer");
  });

  return root.innerHTML;
}

function stripStandaloneTocMarkers(content) {
  const source = String(content || "");
  if (!source.includes("[TOC]") && !source.includes("[toc]")) {
    return source;
  }
  const lines = source.split(/\r?\n/);
  const output = [];
  let fencedCode = null;
  for (const line of lines) {
    const fenceMatch = line.match(/^\s{0,3}(`{3,}|~{3,})/);
    if (fenceMatch) {
      const marker = fenceMatch[1];
      if (!fencedCode) {
        fencedCode = { char: marker[0], length: marker.length };
      } else if (marker[0] === fencedCode.char && marker.length >= fencedCode.length) {
        fencedCode = null;
      }
      output.push(line);
      continue;
    }
    if (!fencedCode && /^\s*\[TOC\]\s*$/i.test(line)) {
      continue;
    }
    output.push(line);
  }
  return output.join("\n");
}

export const ARTICLE_HEADING_ID_PREFIX = "user-content-heading-";

export function sanitizeArticleHtml(html) {
  const purifier = getPurifier();
  if (!purifier) {
    return "";
  }
  return purifier.sanitize(String(html || ""), markdownSanitizeConfig);
}

function render(md, content, inline) {
  const purifier = getPurifier();
  if (!purifier) return "";
  const rendered = inline
    ? md.renderInline(normalizeLatexWhitespace(content))
    : md.render(normalizeLatexWhitespace(stripStandaloneTocMarkers(content)));
  const normalized = normalizeRenderedHtml(purifier.sanitize(rendered, markdownSanitizeConfig));
  return purifier.sanitize(normalized, markdownSanitizeConfig);
}
