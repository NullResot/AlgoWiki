import assert from "node:assert/strict";
import { mkdir, mkdtemp, readFile, readdir, realpath, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test from "node:test";
import { imageLayer, partitionBuild } from "../scripts/image-layers.mjs";

test("Vite bundles and their precompressed copies share a layer", () => {
  for (const [group, name] of [
    ["libraries", "formula-legacy-BpUFGVsq.js"],
    ["libraries", "syntax-123.js"],
    ["libraries", "polyfills-legacy-123.js"],
    ["replay", "replay-123.js"],
    ["app", "ArticlePage-x.css"],
    ["app", "unrecognized-123.js"],
  ]) {
    for (const suffix of ["", ".gz", ".br"]) {
      assert.equal(imageLayer("assets/" + name + suffix), group);
    }
  }
});

test("overlaying image groups restores every original path and byte exactly once", async (t) => {
  const parent = await realpath(tmpdir());
  const root = await mkdtemp(join(parent, "algowiki-layer-"));
  t.after(async () => {
    assert.equal(await realpath(root), root);
    assert.equal(dirname(root), parent);
    await rm(root, { recursive: true });
  });
  const source = join(root, "dist");
  const output = join(root, "split");
  const files = new Map([
    ["index.html", "app"],
    ["replay/index.html", "replay"],
    ["replay/scenes/1.webp", "replay"],
    ["assets/formula-a.js.br", "libraries"],
    ["assets/KaTeX-abc.woff2", "libraries"],
    ["assets/site-x.js.gz", "app"],
    ["assets/welcome.jpg", "images"],
    ["favicon.svg", "images"],
    ["new-directory/未知文件.ext", "app"],
  ]);
  for (const name of files.keys()) {
    await mkdir(dirname(join(source, name)), { recursive: true });
    await writeFile(join(source, name), Buffer.concat([Buffer.from(name), Buffer.from([0, 255])]));
  }
  await partitionBuild(source, output);
  const actual = new Set();
  for (const group of await readdir(output)) {
    const layer = join(output, group);
    for (const path of await readdir(layer, { recursive: true })) {
      const name = path.replaceAll("\\", "/");
      if ([...files.keys()].some((key) => key.startsWith(name + "/"))) continue;
      assert.equal(files.get(name), group);
      assert(!actual.has(name));
      actual.add(name);
      assert.deepEqual(await readFile(join(layer, path)), await readFile(join(source, name)));
    }
  }
  assert.deepEqual(actual, new Set(files.keys()));
  await assert.rejects(partitionBuild(source, output), { code: "EEXIST" });
});
