// node stagecount.mjs CHECKOUT COMPILER.wasm SNIPPET: how many times each timed stage ran in one compile, and its total ms
import { readFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
const [checkout, compilerPath, name] = process.argv.slice(2);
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
  library: bundle(), compilerEnv: { PYSTACHY_TIMING: "1" }, compilerStderr: (b) => err.push(Buffer.from(b)),
});
await mode.warm();
err = [];
await mode.compile(SNIPPETS[name] + "# probe\n");
const n = new Map(), ms = new Map();
for (const line of Buffer.concat(err).toString().split("\n")) {
  const [kind, stage, value] = line.split("\t");
  if (kind !== "pystachy-timing") continue;
  n.set(stage, (n.get(stage) ?? 0) + 1); ms.set(stage, (ms.get(stage) ?? 0) + 1000 * Number(value));
}
for (const [s, k] of n) console.log(`${s.padEnd(28)} x${k} ${ms.get(s).toFixed(1)} ms`);
