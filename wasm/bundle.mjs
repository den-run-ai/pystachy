// Write lib/'s Python files as one bundle for web.mjs's unbundle(), sorted by path.
//   node wasm/bundle.mjs OUT.bundle
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const lib = fileURLToPath(new URL("../lib/", import.meta.url));

function walk(dir, out) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) walk(path, out);
    else if (entry.name.endsWith(".py")) out.push(path);
  }
  return out;
}

export function bundle() {
  const parts = [Buffer.from("PYSTACHY-LIB 1\n")];
  const paths = walk(lib, []).map((p) => relative(lib, p).split(sep).join("/")).sort();
  for (const path of paths) {
    const bytes = readFileSync(join(lib, path));
    parts.push(Buffer.from(`${path}\n${bytes.length}\n`), bytes);
  }
  return Buffer.concat(parts);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  if (process.argv.length !== 3) {
    process.stderr.write("usage: node wasm/bundle.mjs OUT.bundle\n");
    process.exit(2);
  }
  writeFileSync(process.argv[2], bundle());
}
