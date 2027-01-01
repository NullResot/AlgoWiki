import { closeSync, openSync, readSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import legacy from "@vitejs/plugin-legacy";

const devProxyTarget = process.env.VITE_DEV_PROXY_TARGET || "http://127.0.0.1:8001";

// Reserve layout space from each bundled PNG's IHDR without decoding its bitmap.
function wikiImageSizes() {
  const directory = fileURLToPath(new URL("./public/wiki-assets/", import.meta.url));
  const dimensions = {};
  for (const name of readdirSync(directory)) {
    if (!name.endsWith(".png")) continue;
    const header = Buffer.alloc(24);
    const fd = openSync(join(directory, name), "r");
    try {
      if (readSync(fd, header, 0, 24, 0) === 24 && header.toString("ascii", 12, 16) === "IHDR") {
        dimensions["/wiki-assets/" + name] = [header.readUInt32BE(16), header.readUInt32BE(20)];
      }
    } finally {
      closeSync(fd);
    }
  }
  return dimensions;
}

export default defineConfig({
  define: { __WIKI_IMAGE_SIZES__: JSON.stringify(wikiImageSizes()) },
  esbuild: { jsx: "automatic" },
  plugins: [
    vue(),
    legacy({
      targets: [
        "Android >= 5",
        "iOS >= 11",
        "Chrome >= 49",
        "Safari >= 11",
      ],
      modernTargets: [
        "Chrome >= 58",
        "Safari >= 11",
        "iOS >= 11",
      ],
      renderLegacyChunks: true,
      modernPolyfills: true,
    }),
  ],
  build: {
    rollupOptions: {
      input: { site: "index.html", replay: "replay/index.html" },
      output: {
        manualChunks(id) {
          // Both texmath and highlight.js need this tiny CommonJS adapter.
          // Keep it out of the syntax bundle so math-only articles skip that download.
          if (id.endsWith("commonjsHelpers.js")) return "interop";
          if (id.includes("/node_modules/katex/")) return "formula";
          if (id.includes("/node_modules/highlight.js/")) return "syntax";
        },
      },
    },
    cssTarget: ["chrome58", "safari11"],
  },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: devProxyTarget,
        changeOrigin: true,
      },
      "/media": {
        target: devProxyTarget,
        changeOrigin: true,
      },
      "/admin": {
        target: devProxyTarget,
        changeOrigin: true,
      },
    },
  },
});
