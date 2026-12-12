// Code mode compile latency for snippets that a host has not compiled before. One warm host
// (wasm/web.mjs) compiles each snippet ROUNDS times, each compile in a fresh instance of the
// compiler built as Wasm and each source distinct (a numbered comment), so that no cache of
// sources or modules could serve one. It prints a JSON line per snippet with the median, 95th
// percentile (nearest rank) and least compile time in ms. Each snippet calls what it imports, and
// its first module runs and must print what CPython prints.
//
// --stages adds PYSTACHY_TIMING=1 and PYSTACHY_GC=stats to the compiler's environment and prints
// the median of each stage record (docs/internals.md#compiler-stage-timings) and of the
// collector's total instead. Those runs read clocks: take latencies from runs without it.
//
// Run from the checkout after wasm/build.sh runtime-wasm and compiler-wasm:
//   node --no-warnings bench/startup/codemode_compile.mjs [--stages] [--rounds N] [--compiler WASM] [SNIPPET...]
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { performance } from "node:perf_hooks";
import { bundle } from "../../wasm/bundle.mjs";
import { createWebCodeMode } from "../../wasm/web.mjs";

const SNIPPETS = {
  tool: ['from codemode import call\nprint(call("upper", "x"))\n', "X\n"],
  json: ['import json\nprint(json.dumps(json.loads("[1, 2.5, null]")), json.dumps({"a": [1, 2], "b": [3]}, sort_keys=True))\n',
    '[1, 2.5, null] {"a": [1, 2], "b": [3]}\n'],
  re: ['import re\nprint(re.sub(r"\\d+", "#", "a1b22"), re.findall(r"[a-z]+", "ab1cd"))\n', "a#b# ['ab', 'cd']\n"],
  logging: ['import logging\nlogging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")\n'
    + 'logging.getLogger("app").info("%d items", 3)\nprint("ok")\n', "ok\n", "INFO app 3 items\n"],
};
const TOOLS = new Map([["upper", (text) => text.toUpperCase()]]);

const args = process.argv.slice(2);
let stages = false, rounds = 20, compiler = "build/wasm/wasm_from_source.wasm";
const names = [];
while (args.length) {
  const arg = args.shift();
  if (arg === "--stages") stages = true;
  else if (arg === "--rounds") rounds = Number(args.shift());
  else if (arg === "--compiler") compiler = args.shift();
  else if (arg in SNIPPETS) names.push(arg);
  else throw new Error(`unknown argument ${arg}: snippets are ${Object.keys(SNIPPETS).join(", ")}`);
}
assert.ok(Number.isSafeInteger(rounds) && rounds > 0, "--rounds takes a positive integer");

let stderr = [];
const mode = createWebCodeMode({
  runtime: readFileSync("build/wasm/runtime.wasm"), compiler: readFileSync(compiler), library: bundle(),
  compilerEnv: stages ? { PYSTACHY_TIMING: "1", PYSTACHY_GC: "stats" } : {},
  compilerStderr: (bytes) => stderr.push(Buffer.from(bytes)),
});
await mode.warm();

function percentile(sorted, p) {
  return sorted[Math.max(0, Math.ceil(p * sorted.length) - 1)];
}
const median = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  return (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.floor(sorted.length / 2)]) / 2;
};
const ms = (value) => Number(value.toFixed(2));

async function checked(module, expected, expectedErr = "") {
  const out = [], err = [];
  const status = await mode.run(module, { tools: TOOLS, stdout: (b) => out.push(Buffer.from(b)), stderr: (b) => err.push(Buffer.from(b)) });
  assert.equal(status, 0, Buffer.concat(err).toString());
  assert.equal(Buffer.concat(out).toString(), expected);
  assert.equal(Buffer.concat(err).toString(), expectedErr);
}

for (const name of names.length ? names : Object.keys(SNIPPETS)) {
  const [source, expected, expectedErr] = SNIPPETS[name];
  const times = [];
  const records = new Map();
  for (let k = 0; k < rounds; k++) {
    stderr = [];
    const start = performance.now();
    const module = await mode.compile(`${source}# ${k}\n`);
    times.push(performance.now() - start);
    if (k === 0) await checked(module, expected, expectedErr);
    // pystachy-timing\tSTAGE\tSECONDS (a stage that repeats, summed) and gc: N collections, MS ms; ...
    const seen = new Map();
    for (const line of Buffer.concat(stderr).toString().split("\n")) {
      const fields = line.split("\t");
      if (fields[0] === "pystachy-timing") seen.set(fields[1], (seen.get(fields[1]) ?? 0) + 1000 * Number(fields[2]));
      const gc = /^gc: (\d+) collections, ([\d.]+) ms/.exec(line);
      if (gc) {
        seen.set("gc.collections", Number(gc[1]));
        seen.set("gc.total", Number(gc[2]));
      }
    }
    for (const [stage, value] of seen) records.set(stage, [...(records.get(stage) ?? []), value]);
  }
  const sorted = [...times].sort((a, b) => a - b);
  const line = { snippet: name, rounds, node: process.version, compiler, median_ms: ms(median(times)),
    p95_ms: ms(percentile(sorted, 0.95)), min_ms: ms(sorted[0]) };
  if (stages) {
    line.stages_ms = Object.fromEntries([...records].map(([stage, values]) => {
      assert.equal(values.length, rounds, `${stage} is missing from some compiles`);
      return [stage, ms(median(values))];
    }));
  }
  console.log(JSON.stringify(line));
}
