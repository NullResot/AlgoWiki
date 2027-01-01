import katex from "katex";
import texmath from "markdown-it-texmath";

// Vite loads formula styles with the reader, not the first visit to the home page.
if (import.meta.env?.MODE) void import("katex/dist/katex.min.css");

export function enableMath(md) {
  md.use(texmath, {
    engine: katex,
    delimiters: ["dollars", "brackets", "beg_end"],
    katexOptions: {
      throwOnError: false,
      strict: "warn",
      output: "htmlAndMathml",
      trust: false,
    },
  });
}
