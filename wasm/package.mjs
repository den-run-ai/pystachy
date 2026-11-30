// Assemble the code mode package in a directory: wasm/package/index.mjs, the hosts it imports,
// runtime.wasm, the source compiler as compiler.wasm, lib/'s files as lib.bundle, the licenses,
// a package.json at the checkout's VERSION and SHA256SUMS. Needs wasm/build.sh runtime-wasm and
// compiler-wasm.
//   node wasm/package.mjs OUTDIR        (then npm pack OUTDIR for a tarball)
import { createHash } from "node:crypto";
import { copyFileSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { bundle } from "./bundle.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const decoder = new TextDecoder();

// The JavaScript that index.mjs imports, from wasm/
export const HOSTS = ["web.mjs", "web_worker.mjs", "wasi.mjs", "link.mjs", "tools.mjs"];

function uleb(bytes, at) {
  let value = 0;
  for (let shift = 0; shift < 35; shift += 7) {
    if (at >= bytes.length) break;
    const byte = bytes[at++];
    value += (byte & 0x7f) * 2 ** shift;
    if ((byte & 0x80) === 0) return [value, at];
  }
  throw new Error("invalid LEB128 integer in a Wasm module");
}

// A module without its DWARF (.debug_*) and name sections, which no host reads: Pystachy's
// tracebacks come from a program's own pystachy.lines section (tir_wasm.py).
export function stripped(input) {
  const bytes = new Uint8Array(input);
  if (bytes.length < 8 || decoder.decode(bytes.subarray(0, 4)) !== "\0asm") throw new Error("not a Wasm module");
  const kept = [bytes.subarray(0, 8)];
  let at = 8;
  while (at < bytes.length) {
    const start = at;
    const id = bytes[at++];
    const [size, body] = uleb(bytes, at);
    const end = body + size;
    if (end > bytes.length) throw new Error("truncated Wasm section");
    let drop = false;
    if (id === 0) {
      const [length, name] = uleb(bytes, body);
      const text = decoder.decode(bytes.subarray(name, name + length));
      drop = text === "name" || text.startsWith(".debug_");
    }
    if (!drop) kept.push(bytes.subarray(start, end));
    at = end;
  }
  return Buffer.concat(kept);
}

// package.json's version: VERSION without its v (v0.8.0-alpha.1: 0.8.0-alpha.1)
export function packageVersion() {
  return readFileSync(join(root, "VERSION"), "utf8").trim().replace(/^v/, "");
}

export function writePackage(out) {
  mkdirSync(out, { recursive: true });
  const files = new Map();
  const add = (name, bytes) => {
    writeFileSync(join(out, name), bytes);
    files.set(name, bytes);
  };
  const built = (name) => {
    try {
      return readFileSync(join(root, "build/wasm", name));
    } catch {
      throw new Error(`no build/wasm/${name}: run wasm/build.sh runtime-wasm and compiler-wasm`);
    }
  };
  add("runtime.wasm", stripped(built("runtime.wasm")));
  add("compiler.wasm", stripped(built("wasm_from_source.wasm")));
  add("lib.bundle", bundle());
  for (const name of ["index.mjs", "README.md"]) add(name, readFileSync(join(root, "wasm/package", name)));
  for (const name of HOSTS) add(name, readFileSync(join(root, "wasm", name)));
  for (const name of ["LICENSE", "THIRD_PARTY_NOTICES"]) add(name, readFileSync(join(root, name)));
  add("LICENSE-Boost", readFileSync(join(root, "ryu/LICENSE-Boost")));
  const manifest = {
    // (the published name and registry are the maintainers' decision: private until then)
    name: "pystachy-codemode",
    version: packageVersion(),
    private: true,
    description: "Compile and run Python code mode snippets as WebAssembly in Node, Deno and browsers",
    license: "MIT",
    type: "module",
    exports: { ".": "./index.mjs", "./web": "./web.mjs", "./worker": "./web_worker.mjs" },
    engines: { node: ">=22" },
    repository: { type: "git", url: "https://github.com/den-run-ai/pystachy" },
    files: [...files.keys(), "package.json", "SHA256SUMS"].sort(),
  };
  add("package.json", Buffer.from(`${JSON.stringify(manifest, null, 2)}\n`));
  const sums = [...files].sort(([a], [b]) => (a < b ? -1 : 1))
    .map(([name, bytes]) => `${createHash("sha256").update(bytes).digest("hex")}  ${name}\n`).join("");
  writeFileSync(join(out, "SHA256SUMS"), sums);
  const extra = readdirSync(out).filter((name) => name !== "SHA256SUMS" && !files.has(name));
  if (extra.length > 0) throw new Error(`${out} holds files the package does not: ${extra.join(", ")}`);
  return manifest;
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  if (process.argv.length !== 3) {
    process.stderr.write("usage: node wasm/package.mjs OUTDIR\n");
    process.exit(2);
  }
  const manifest = writePackage(process.argv[2]);
  process.stdout.write(`${manifest.name}@${manifest.version}: ${manifest.files.length} files in ${process.argv[2]}\n`);
}
