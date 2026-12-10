// warm.mjs CHECKOUT COMPILER.wasm [ROUNDS]: one warm code mode host (CHECKOUT/wasm/web.mjs): each snippet
// compiled ROUNDS times (a fresh Wasm instance each), with the time of each compile, the process's RSS after
// it and its peak RSS. WARM_ENV: JSON of variables for the compiler. WARM_ONLY: comma-separated snippet names.
import { readFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
const [checkout, compiler, roundsArg] = process.argv.slice(2);
const rounds = Number(roundsArg ?? 4);
const { createWebCodeMode } = await import(pathToFileURL(path.join(checkout, "wasm/web.mjs")).href);
const { bundle } = await import(pathToFileURL(path.join(checkout, "wasm/bundle.mjs")).href);
const all = {
  tool: 'from codemode import call\nprint(call("x", "y"))\n',
  json: 'import json\nprint(json.dumps(json.loads("[1, 2]")))\n',
  re: 'import re\nprint(re.findall(r"\\d+", "a1b22"))\n',
  tomllib: 'import tomllib\nprint(tomllib.loads("a = 1"))\n',
  logging: 'import logging\nlogging.basicConfig(level=logging.INFO)\nlogging.getLogger("x").info("%d", 1)\nprint("ok")\n',
  lib_logging: readFileSync(path.join(checkout, "tests/programs/library/lib_logging.py"), "utf8"),
};
const only = process.env.WARM_ONLY ? process.env.WARM_ONLY.split(",") : Object.keys(all);
const rss = () => process.memoryUsage().rss / 2 ** 20;
const hwm = () => Number(/VmHWM:\s+(\d+)/.exec(readFileSync("/proc/self/status", "utf8"))[1]) / 1024;
const cwd = process.cwd();
process.chdir(checkout);
const library = bundle();
process.chdir(cwd);
const mode = createWebCodeMode({
  runtime: readFileSync(path.join(checkout, "build/wasm/runtime.wasm")), compiler: readFileSync(compiler), library,
  compilerEnv: JSON.parse(process.env.WARM_ENV ?? "{}"),
});
const t0 = performance.now();
await mode.compile(all.tool);
console.log(`first compile ${(performance.now() - t0).toFixed(0)} ms  rss ${rss().toFixed(0)} MiB`);
for (const name of only) {
  const times = [], sizes = [];
  for (let k = 0; k < rounds; k++) {
    const t = performance.now();
    try { await mode.compile(all[name] + `# ${k}\n`); } catch (error) { console.log(name, "failed:", String(error.message).slice(0, 200)); break; }
    times.push(performance.now() - t);
    sizes.push(rss());
  }
  console.log(name.padEnd(12), times.map((t) => t.toFixed(0)).join("/"), "ms   rss after", sizes.map((s) => s.toFixed(0)).join("/"), `MiB  peak ${hwm().toFixed(0)} MiB`);
}
