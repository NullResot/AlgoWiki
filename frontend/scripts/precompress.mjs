import { readdir, readFile, writeFile } from "node:fs/promises";
import { promisify } from "node:util";
import { brotliCompress, constants, gzip } from "node:zlib";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const brotli = promisify(brotliCompress);
const gz = promisify(gzip);
const directory = fileURLToPath(new URL("../dist/assets/", import.meta.url));
let files = 0;

for (const name of await readdir(directory)) {
  if (!/\.(?:css|js)$/.test(name)) continue;
  const path = join(directory, name);
  const source = await readFile(path);
  if (source.length < 1024) continue;
  const [br, zipped] = await Promise.all([
    brotli(source, { params: { [constants.BROTLI_PARAM_QUALITY]: 8 } }),
    gz(source, { level: 9 }),
  ]);
  await Promise.all([writeFile(path + ".br", br), writeFile(path + ".gz", zipped)]);
  files++;
}
console.log(`Precompressed ${files} JS/CSS assets for Brotli and gzip clients.`);
