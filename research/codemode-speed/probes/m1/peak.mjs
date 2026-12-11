// node peak.mjs CHECKOUT COMPILER.wasm ROUNDS SNIPPET...: median seconds (ms) and allocated MiB per Wasm backend phase
import { readFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
const [checkout, compilerPath, roundsArg, ...names] = process.argv.slice(2);
const { bundle } = await import(pathToFileURL(path.join(checkout, "wasm/bundle.mjs")).href);
const { createWebCodeMode } = await import(pathToFileURL(path.join(checkout, "wasm/web.mjs")).href);
const SNIPPETS = {
  json: 'import json\nprint(json.dumps(json.loads("[1, 2.5, null]")), json.dumps({"a": [1, 2], "b": [3]}, sort_keys=True))\n',
  re: 'import re\nprint(re.sub(r"\\d+", "#", "a1b22"), re.findall(r"[a-z]+", "ab1cd"))\n',
  logging: 'import logging\nlogging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")\nlogging.getLogger("app").info("%d items", 3)\nprint("ok")\n',
};
let err = [];
const mode = createWebCodeMode({
  runtime: readFileSync(path.join(checkout, "build/wasm/runtime.wasm")),
  compiler: readFileSync(compilerPath),
  library: bundle(), compilerEnv: { PYSTACHY_TIMING: "1", PYSTACHY_GC: "stats" }, compilerStderr: (b) => err.push(Buffer.from(b)),
});
await mode.warm();
const median = (v) => { const s = [...v].sort((a, b) => a - b); return (s[Math.floor((s.length - 1) / 2)] + s[Math.floor(s.length / 2)]) / 2; };
for (const name of names) {
  const ms = new Map(), mib = new Map();
  for (let k = 0; k < Number(roundsArg); k++) {
    err = [];
    await mode.compile(SNIPPETS[name] + `# ${k}\n`);
    const seen = new Map(), bytes = new Map();
    for (const line of Buffer.concat(err).toString().split("\n")) {
      const [kind, stage, value] = line.split("\t");
      if (kind === "pystachy-timing") seen.set(stage, (seen.get(stage) ?? 0) + 1000 * Number(value));
      if (kind === "pystachy-allocated") bytes.set(stage, (bytes.get(stage) ?? 0) + Number(value) / 2 ** 20);
      const gc = /^gc: (\d+) collections, ([\d.]+) ms; heap peak ([\d.]+) MiB/.exec(line);
      if (gc) { seen.set("gc.ms", Number(gc[2])); seen.set("gc.n", Number(gc[1])); seen.set("gc.peak", Number(gc[3])); }
    }
    for (const [s, v] of seen) ms.set(s, [...(ms.get(s) ?? []), v]);
    for (const [s, v] of bytes) mib.set(s, [...(mib.get(s) ?? []), v]);
  }
  console.log(name);
  for (const [s, v] of ms) console.log(`  ${s.padEnd(28)} ${median(v).toFixed(1).padStart(8)} ms ${mib.has(s) ? median(mib.get(s)).toFixed(1).padStart(8) + " MiB" : ""}`);
  for (const [s, v] of mib) if (!ms.has(s)) console.log(`  ${s.padEnd(28)} ${"".padStart(11)} ${median(v).toFixed(1).padStart(8)} MiB`);
}
