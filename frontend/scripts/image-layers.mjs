import { constants } from "node:fs";
import { copyFile, mkdir, readdir } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

// All groups are overlaid at the same web root. Keep compressed siblings
// with their source, and default new Vite outputs to the application layer.
export function imageLayer(path) {
  if (path.startsWith("replay/") || path.startsWith("assets/replay-")) return "replay";
  if (/^assets\/(?:formula|syntax|polyfills|interop)-/.test(path) || /\.(?:ttf|woff2?)$/i.test(path)) {
    return "libraries";
  }
  if (/\.(?:avif|gif|jpe?g|png|svg|webp)$/i.test(path)) return "images";
  return "app";
}

export async function partitionBuild(dist, output) {
  // An existing directory may contain stale bundles. Fail rather than merge
  // another build into it or remove anything outside this build.
  await mkdir(output);
  for (const name of ["replay", "libraries", "images", "app"]) {
    await mkdir(join(output, name));
  }
  async function visit(prefix) {
    const entries = await readdir(join(dist, prefix), { withFileTypes: true });
    for (const entry of entries) {
      const path = prefix + entry.name;
      if (entry.isDirectory()) {
        await visit(path + "/");
      } else if (entry.isFile()) {
        const dest = join(output, imageLayer(path), path);
        await mkdir(dirname(dest), { recursive: true });
        await copyFile(join(dist, path), dest, constants.COPYFILE_EXCL);
      } else {
        throw new Error("Unsupported build entry: " + path);
      }
    }
  }
  await visit("");
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const dist = fileURLToPath(new URL("../dist/", import.meta.url));
  const output = fileURLToPath(new URL("../../image-layers/", import.meta.url));
  await partitionBuild(dist, output);
}
