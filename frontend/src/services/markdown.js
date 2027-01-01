// Synchronous API for screens that need code and math as the user types.
import hljs from "highlight.js/lib/common";
import { createMarkdownRenderer } from "./markdownCore.js";
import { enableMath } from "./markdownMath.js";

export { ARTICLE_HEADING_ID_PREFIX, sanitizeArticleHtml } from "./markdownCore.js";
export const { renderMarkdown, renderInlineMarkdown } = createMarkdownRenderer(hljs, enableMath);
