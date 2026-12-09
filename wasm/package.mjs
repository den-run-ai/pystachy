// Assemble the code mode package in a directory: wasm/package/index.mjs, the hosts it imports,
// runtime.wasm, the source compiler as compiler.wasm, lib/'s files as lib.bundle, the licenses,
// a package.json at the checkout's VERSION and SHA256SUMS. Needs wasm/build.sh runtime-wasm and
// compiler-wasm. --check verifies a built package for its release tag as npm would install it
// (checkPackage) and packs its tarball, for the Release workflow's npm path.
//   node wasm/package.mjs OUTDIR        (then npm pack OUTDIR for a tarball)
//   node wasm/package.mjs --check PACKAGE_DIR TAG OUTDIR
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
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
    name: "pystachy",
    version: packageVersion(),
    description: "Compile and run Python code mode snippets as WebAssembly in Node and browsers",
    license: "MIT",
    type: "module",
    exports: { ".": "./index.mjs", "./web": "./web.mjs", "./worker": "./web_worker.mjs" },
    engines: { node: ">=22" },
    // (as npm writes it: npm publish's provenance compares it with the publishing repository)
    repository: { type: "git", url: "git+https://github.com/den-run-ai/pystachy.git" },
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

// The npm dist-tag for a version: its prerelease's first identifier (0.8.0-alpha.2: alpha), else
// latest, so that installing the package without a tag never takes a prerelease.
export function distTag(version) {
  return /^\d+\.\d+\.\d+-([0-9A-Za-z]+)/.exec(version)?.[1] ?? "latest";
}

// The package README's example prints this (console.log of execute's result).
const EXAMPLE_OUTPUT = "{ status: 0, stdout: 'open 2\\n', stderr: '' }\n";

// Check a built package as npm delivers it: its files match SHA256SUMS and package.json's list,
// npm packs exactly those files into out, and in an empty project there, the tarball installed
// offline (the package has no dependencies), the README's example and each export run by the
// package's name. Returns the tarball's path; throws on the first failure.
export function checkPackage(dir, out) {
  // (absolute: npm runs in out, and reads a bare relative folder such as npm/package as a GitHub repository)
  dir = resolve(dir);
  out = resolve(out);
  const manifest = JSON.parse(readFileSync(join(dir, "package.json"), "utf8"));
  const sums = readFileSync(join(dir, "SHA256SUMS"), "utf8").trimEnd().split("\n").map((line) => line.split("  "));
  for (const [sum, name] of sums) {
    if (createHash("sha256").update(readFileSync(join(dir, name))).digest("hex") !== sum) {
      throw new Error(`${name} does not match SHA256SUMS`);
    }
  }
  const same = (a, b) => JSON.stringify([...a].sort()) === JSON.stringify([...b].sort());
  if (!same([...sums.map(([, name]) => name), "SHA256SUMS"], manifest.files)) {
    throw new Error("SHA256SUMS and package.json list different files");
  }
  const run = (command, args, cwd) => {
    const result = spawnSync(command, args, { cwd, encoding: "utf8", env: { ...process.env, npm_config_update_notifier: "false" } });
    if (result.status !== 0) throw new Error(`${command} ${args.join(" ")} failed: ${result.stderr || result.error}`);
    return result.stdout;
  };
  mkdirSync(out, { recursive: true });
  const [packed] = JSON.parse(run("npm", ["pack", dir, "--pack-destination", out, "--json"], out));
  if (!same(packed.files.map((file) => file.path), manifest.files)) throw new Error("npm packs other files than package.json lists");
  const project = mkdtempSync(join(out, "project-"));
  try {
    writeFileSync(join(project, "package.json"), JSON.stringify({ name: "consumer", private: true, type: "module" }));
    run("npm", ["install", "--offline", "--no-audit", "--no-fund", "--ignore-scripts", join(out, packed.filename)], project);
    const [, example] = /```js\n([\s\S]*?)```/.exec(readFileSync(join(dir, "README.md"), "utf8"));
    writeFileSync(join(project, "example.mjs"), example);
    const printed = run(process.execPath, ["example.mjs"], project);
    if (printed !== EXAMPLE_OUTPUT) throw new Error(`the README's example printed ${JSON.stringify(printed)}`);
    writeFileSync(join(project, "exports.mjs"), `import { createCodeMode } from "${manifest.name}";
import { createWebCodeMode } from "${manifest.name}/web";
import { createWorkerCodeMode } from "${manifest.name}/worker";
console.log([createCodeMode, createWebCodeMode, createWorkerCodeMode].map((f) => typeof f).join(" "));
`);
    if (run(process.execPath, ["exports.mjs"], project) !== "function function function\n") throw new Error("an export is not a function");
  } finally {
    rmSync(project, { recursive: true, force: true });
  }
  return join(out, packed.filename);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const args = process.argv.slice(2);
  if (args[0] === "--check" && args.length === 4) {
    // (prints the version, dist-tag and tarball as GITHUB_OUTPUT lines)
    const [, dir, tag, out] = args;
    const manifest = JSON.parse(readFileSync(join(dir, "package.json"), "utf8"));
    if (`v${manifest.version}` !== tag) throw new Error(`the package is ${manifest.version}, not ${tag}`);
    if (manifest.private !== undefined) throw new Error("the package is marked private");
    const tarball = checkPackage(dir, out);
    process.stdout.write(`version=${manifest.version}\ndist_tag=${distTag(manifest.version)}\ntarball=${tarball}\n`);
  } else if (args.length === 1 && !args[0].startsWith("-")) {
    const manifest = writePackage(args[0]);
    process.stdout.write(`${manifest.name}@${manifest.version}: ${manifest.files.length} files in ${args[0]}\n`);
  } else {
    process.stderr.write("usage: node wasm/package.mjs OUTDIR | --check PACKAGE_DIR TAG OUTDIR\n");
    process.exit(2);
  }
}
