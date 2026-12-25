// Integration tests use the native source frontend, the WASI runtime and the LLVM fallback.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, open, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { basename, join, relative } from "node:path";
import test from "node:test";
import { createCodeMode, createCompiler } from "./codemode.mjs";
import { createRunner } from "./run.mjs";

const source = 'from codemode import call\nprint(call("lookup", "α"))\n';
const generatorBody = `
def values():
    try:
        yield 42
    finally:
        print("", end="")
for v in values():
    print(v)
`;
const generator = source + generatorBody;

// Compile through LLVM: WASM_DIRECT=0 makes the direct emitter refuse every module, as no Python
// construct is sure to stay refused (#1746). Both frontends read it when they start.
async function viaLLVM(compile) {
  process.env.WASM_DIRECT = "0";
  try {
    return await compile();
  } finally {
    delete process.env.WASM_DIRECT;
  }
}

test("LLVM fallback catches Python exceptions and lets host errors escape", async t => {
  const script = `from codemode import call

def parse():
    try:
        yield int(call("value", "number"))
    finally:
        print("", end="")

try:
    for value in parse():
        print(value)
except BaseException as e:
    print("caught", str(e))
`;
  const artifact = await viaLLVM(() => createCompiler()(script));
  assert.equal(artifact.backend, "llvm");
  const run = createRunner();
  const directory = await mkdtemp(join(tmpdir(), "pystachy-command-eh-"));
  t.after(() => rm(directory, { recursive: true, force: true }));
  const out = await open(join(directory, "out"), "w");
  const err = await open(join(directory, "err"), "w");
  t.after(() => Promise.all([out.close(), err.close()]));
  const execute = value => run(artifact.module, {
    tools: new Map([["value", value]]), stdout: out.fd, stderr: err.fd,
  });
  assert.equal(await execute(() => "7"), 0);
  assert.equal(await execute(() => "bad"), 0);
  assert.equal(await execute(() => { throw new Error("tool failed"); }), 134);
  assert.equal(await readFile(join(directory, "out"), "utf8"), "7\ncaught invalid literal for int() with base 10: 'bad'\n");
  assert.match(await readFile(join(directory, "err"), "utf8"), /wasm trap: .*tool failed/);
});

test("source strings and a generator fallback call the host once per run", async t => {
  const dir = await mkdtemp(join(tmpdir(), "pystachy-tools-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const path = join(dir, "program.py"), wasm = join(dir, "program.wasm");
  const log = join(dir, "route");
  const options = {};
  let calls = 0;
  options.tools = new Map([["lookup", key => {
    assert.equal(key, "α");
    return `item ${++calls}`;
  }]]);
  const output = join(dir, "out");
  const stream = await open(output, "w");
  t.after(() => stream.close());
  options.stdout = stream.fd;
  const runPython = createCodeMode();
  const direct = createCodeMode({ fallback: false });
  const timedOptions = { ...options, executionTimeoutMs: 2000 };
  assert.equal(await direct(source, timedOptions), 0);
  assert.equal(await direct(source, options), 0);
  await assert.rejects(viaLLVM(() => direct(generator, options)), { code: 3 });
  await assert.rejects(runPython("print(unknown_name)\n", options), { code: 1 });
  assert.equal(calls, 2);
  assert.equal(await viaLLVM(() => runPython(generator, timedOptions)), 0);

  await writeFile(path, generator);
  const build = spawnSync("wasm/build.sh", ["tir", path, wasm], {
    env: { ...process.env, WASM_TIR_LOG: log, WASM_DIRECT: "0" }, encoding: "utf8",
  });
  assert.equal(build.status, 0, build.stderr);
  assert.match(await readFile(log, "utf8"), / refused: /);
  const compiled = await WebAssembly.compile(await readFile(wasm));
  assert.equal(WebAssembly.Module.customSections(compiled, "pystachy.data").length, 0);
  assert.equal(await createRunner()(compiled, options), 0);
  assert.equal(await readFile(output, "utf8"), "item 1\nitem 2\nitem 3\n42\nitem 4\n42\n");
});

test("precompiled programs report their route and take fresh state and grants on each run", async t => {
  const compile = createCompiler();
  const run = createRunner();
  const stateful = `import os
from codemode import call
name = "PYSTACHY_WASM_REUSE_TEST"
os.environ[name] = call("lookup", os.getenv(name, "fresh"))
print(os.environ[name])
`;
  const dir = await mkdtemp(join(tmpdir(), "pystachy-compile-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const path = join(dir, "out");
  const output = await open(path, "w");
  t.after(() => output.close());
  for (const backend of ["direct", "llvm"]) {
    const build = () => compile(stateful + generatorBody);
    const artifact = await (backend === "direct" ? build() : viaLLVM(build));
    assert.ok(artifact.module instanceof WebAssembly.Module);
    assert.equal(artifact.backend, backend);
    if (backend === "llvm") assert.match(artifact.refusal, /^tir_wasm: refused: WASM_DIRECT=0/);
    else assert.equal(artifact.refusal, null);
    for (const reply of ["first", "second"]) {
      const tools = new Map([["lookup", previous => {
        assert.equal(previous, "fresh");
        return reply;
      }]]);
      assert.equal(await run(artifact.module, { tools, stdout: output.fd }), 0);
    }
  }
  assert.equal(await readFile(path, "utf8"), "first\n42\nsecond\n42\nfirst\n42\nsecond\n42\n");
  await assert.rejects(compile("print(unknown_name)\n"), { code: 1, message: /unknown_name/ });
  await assert.rejects(viaLLVM(() => createCompiler({ fallback: false })(generator)), { code: 3, message: /refused: WASM_DIRECT=0/ });
  // dynamic Any's modules are emitted directly
  assert.equal((await createCompiler({ fallback: false })("# pystachy: dynamic-any\n" + stateful)).backend, "direct");
});

test("a compilation reports what it warned of on either route, apart from its error", async () => {
  const compile = createCompiler();
  assert.equal((await compile(source)).warnings, "");
  // (a display of values that no one type holds compiles on a second attempt, with a warning)
  const mixed = 'doc = {"name": "x", "tags": ["a", "b"], "size": 3}\nprint(doc)\n';
  const retry = /^pystachy: warning: retrying with \S+ compiled with dynamic Any, as if it began with '# pystachy: dynamic-any' \(.*\)\n$/;
  process.env.PYSTACHY_DYNAMIC_ANY_FALLBACK = "1";
  try {
    const fell = await compile(mixed);
    assert.equal(fell.backend, "direct");
    assert.match(fell.warnings, retry);
    // through LLVM the frontend's warnings are the same, and the refusal is the emitter's reason alone
    const linked = await viaLLVM(() => compile(mixed));
    assert.equal(linked.backend, "llvm");
    assert.equal(linked.warnings, fell.warnings);
    assert.match(linked.refusal, /^tir_wasm: refused: WASM_DIRECT=0/);
    assert.doesNotMatch(linked.refusal, /warning:/);
    // a compilation that fails after a retry: the error is the message, the retry a warning
    const failing = compile(mixed + "print(unknown_name)\n");
    await assert.rejects(failing, (error) => {
      assert.equal(error.code, 1);
      assert.match(error.message, /^\S+:3: error: name 'unknown_name' is not defined$/);
      assert.match(error.warnings, retry);
      return true;
    });
    // with the fallback to LLVM off, a refusal is an error, and what the frontend warned of its warnings
    await assert.rejects(viaLLVM(() => createCompiler({ fallback: false })(mixed)), (error) => {
      assert.equal(error.code, 3);
      assert.match(error.message, /^tir_wasm: refused: WASM_DIRECT=0/);
      assert.equal(error.warnings, fell.warnings);
      return true;
    });
    // PYSTACHY_TIMING=1's records are no warnings, and no part of an error or a refusal
    process.env.PYSTACHY_TIMING = "1";
    try {
      assert.equal((await compile(source)).warnings, "");
      assert.equal((await compile(mixed)).warnings, fell.warnings);
      const timed = await viaLLVM(() => compile(mixed));
      assert.equal(timed.warnings, fell.warnings);
      assert.doesNotMatch(timed.refusal, /pystachy-timing/);
      await assert.rejects(compile("print(unknown_name)\n"), (error) => {
        assert.equal(error.code, 1);
        assert.match(error.message, /^\S+:1: error: name 'unknown_name' is not defined$/);
        assert.match(error.warnings, retry);
        return true;
      });
    } finally {
      delete process.env.PYSTACHY_TIMING;
    }
  } finally {
    delete process.env.PYSTACHY_DYNAMIC_ANY_FALLBACK;
  }
  await assert.rejects(compile("print(unknown_name)\n"), { code: 1, warnings: "", message: /^\S+:1: error: name 'unknown_name' is not defined$/ });
});

test("Python's recursion limit, not the host's stack, ends deep recursion on both routes", async t => {
  const program = `import sys
from codemode import call

def depth(n: int) -> int:
    if n == 0:
        return int(call("leaf", "bottom"))
    return depth(n - 1) + 1

sys.setrecursionlimit(60000)
print(depth(50000))
try:
    depth(100000)
except RecursionError:
    print("RecursionError")
`;
  const dir = await mkdtemp(join(tmpdir(), "pystachy-depth-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const output = await open(join(dir, "out"), "w");
  t.after(() => output.close());
  const tools = new Map([["leaf", () => "7"]]);
  for (const backend of ["direct", "llvm"]) {
    const artifact = await (backend === "direct" ? createCompiler()(program) : viaLLVM(() => createCompiler()(program)));
    assert.equal(artifact.backend, backend);
    assert.equal(await createRunner()(artifact.module, { tools, stdout: output.fd }), 0);
  }
  assert.equal(await readFile(join(dir, "out"), "utf8"), "50007\nRecursionError\n50007\nRecursionError\n");
});

test("a deadline applies to a directly compiled Python loop", async () => {
  const run = createCodeMode({ fallback: false });
  const countdown = "i = 1073741824\nwhile i > 0:\n    i -= 1\n";
  await assert.rejects(run(countdown, { executionTimeoutMs: 25 }), { code: "ERR_SCRIPT_EXECUTION_TIMEOUT" });
});

test("direct exceptions, object dispatch and key layouts match CPython", async t => {
  const compile = createCompiler({ fallback: false });
  const run = createRunner();
  const dir = await mkdtemp(join(tmpdir(), "pystachy-exceptions-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const exceptions = [
    "exc_handler_loop_values", "exc_raise", "exc_finally", "exc_recursion_unwind", "exc_uncaught", "exc_exit",
    "exc_class_try", "exc_class_exit", "exc_class_exit_msg",
  ];
  const cases = [
    ...exceptions.map(name => `exceptions/${name}`), "classes/object_containers", "containers/dict_user_hash",
    "containers/tuple_runtime_object_compare", "generics/template_empty_forward",
    "classes/builtin_dict_basic", "classes/builtin_list_token_list",
    "reflection/callables", "exceptions/exc_class_values", "generators/gen_resume_typed_iterators",
    "generators/gen_suspend_temporaries", "generators/gen_protocol_noeh", "generators/gen_resume_depth", "generators/gen_tree",
    "library/lib_atexit", "library/lib_atexit_exit", "library/lib_atexit_uncaught",
    // Protocol values call through interface tables
    "classes/protocol_append", "generators/iterator_join_dynamic",
  ];
  for (const fixture of cases) {
    await t.test(fixture, async t => {
      const prefix = `tests/programs/${fixture}`;
      const name = basename(fixture);
      const { module } = await compile(await readFile(`${prefix}.py`, "utf8"));
      const out = join(dir, `${name}.out`), err = join(dir, `${name}.err`);
      const stdout = await open(out, "w"), stderr = await open(err, "w");
      t.after(() => Promise.all([stdout.close(), stderr.close()]));
      const status = await run(module, { stdout: stdout.fd, stderr: stderr.fd });
      assert.equal(await readFile(out, "utf8") + `[exit ${status}]\n`, await readFile(`${prefix}.out`, "utf8"));
      const expectedError = await readFile(`${prefix}.err`, "utf8").catch(error => {
        if (error.code === "ENOENT") return "";
        throw error;
      });
      // CPython recordings keep the last stderr line. Check both ignored callbacks in full,
      // and the rest without a traceback (tests/run.sh's untraced; see the traceback test below).
      const prefixError = name === "lib_atexit" ?
        "Exception ignored in atexit callback:\nSystemExit: 3\nException ignored in atexit callback:\n" : "";
      const untraced = (await readFile(err, "utf8")).replace(/^Traceback \(most recent call last\):\n(?: {2}.*\n)*/gm, "");
      assert.equal(untraced, prefixError + expectedError);
    });
  }
});

test("Python handlers cannot catch a host tool failure", async t => {
  const dir = await mkdtemp(join(tmpdir(), "pystachy-tool-trap-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const err = join(dir, "err");
  const stderr = await open(err, "w");
  t.after(() => stderr.close());
  const program = `from codemode import call
try:
    call("lookup", "")
except BaseException:
    raise SystemExit(77)
`;
  const tools = new Map([["lookup", () => { throw new Error("host tool failed"); }]]);
  const status = await createCodeMode({ fallback: false })(program, { tools, stderr: stderr.fd });
  assert.equal(status, 134);
  assert.equal(await readFile(err, "utf8"), "wasm trap: host tool failed\n");
});

test("a memory limit ends a program that outgrows it with MemoryError on both routes", async t => {
  const dir = await mkdtemp(join(tmpdir(), "pystachy-memory-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const out = join(dir, "out"), err = join(dir, "err");
  const stdout = await open(out, "w"), stderr = await open(err, "w");
  t.after(() => Promise.all([stdout.close(), stderr.close()]));
  const run = createRunner();
  const big = "xs = [i for i in range(20_000_000)]\nprint(len(xs))\n";
  for (const route of ["direct", "llvm"]) {
    const compile = source => (route === "direct" ? createCompiler()(source) : viaLLVM(() => createCompiler()(source)));
    const options = memoryLimit => ({ memoryLimit, stdout: stdout.fd, stderr: stderr.fd });
    const { module, backend } = await compile(big);
    assert.equal(backend, route);
    assert.equal(await run(module, options(64 << 20)), 1);
    const small = (await compile('print("fits")\n')).module;
    assert.equal(await run(small, options(32 << 20)), 0);
    await assert.rejects(run(small, options(1 << 20)), { code: "ERR_OUT_OF_RANGE", message: /initial memory/ });
  }
  assert.equal(await readFile(out, "utf8"), "fits\nfits\n");
  assert.equal(await readFile(err, "utf8"), "MemoryError\n".repeat(2));
});

test("a JSON tool result runs directly with the typed decoder", async t => {
  const source = await readFile(new URL("../bench/startup/wasm_json_filter.py", import.meta.url), "utf8");
  const { module, backend } = await createCompiler({ fallback: false })(source + `
try:
    print(count_open_issues())
except json.JSONDecodeError as e:
    print(e.msg, e.pos)
except TypeError as e:
    print(str(e))
`);
  assert.equal(backend, "direct");
  const dir = await mkdtemp(join(tmpdir(), "pystachy-json-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const out = await open(join(dir, "out"), "w");
  t.after(() => out.close());
  const run = createRunner();
  const replies = [
    JSON.stringify([{ state: "open", title: "雪" }, { state: null }, { state: "öpen" }, { state: "open" }]),
    "[]", "{}", "[null]", '["雪",]',
  ];
  for (const reply of replies) {
    const tools = new Map([["issue_records", project => {
      assert.equal(project, "pystachy");
      return reply;
    }]]);
    assert.equal(await run(module, { tools, stdout: out.fd }), 0);
  }
  assert.equal(await readFile(join(dir, "out"), "utf8"),
    "2\n0\nexpected an array of issues\nexpected an issue object\nIllegal trailing comma before end of array 4\n");
});

test("the direct JSON codec reaches the recorded nesting limit", async t => {
  const prefix = "tests/programs/library/json_depth";
  const dir = await mkdtemp(join(tmpdir(), "pystachy-json-depth-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const output = await open(join(dir, "out"), "w");
  t.after(() => output.close());
  const run = createCodeMode({ fallback: false });
  const status = await run(await readFile(`${prefix}.py`, "utf8"), { stdout: output.fd });
  assert.equal(await readFile(join(dir, "out"), "utf8") + `[exit ${status}]\n`,
    await readFile(`${prefix}.out`, "utf8"));
});

test("the frontend built as Wasm compiles in this process as the native one does", {
  skip: !existsSync("build/wasm/wasm_from_source.wasm") && "wasm/build.sh compiler-wasm builds it",
}, async t => {
  const dir = await mkdtemp(join(tmpdir(), "pystachy-wasm-frontend-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const output = await open(join(dir, "out"), "w");
  t.after(() => output.close());
  const compilers = ["build/wasm/wasm_from_source", "build/wasm/wasm_from_source.wasm"].map(compiler => createCompiler({ compiler }));
  const tools = new Map([["lookup", key => `item ${key}`]]);
  const platform = await readFile("tests/programs/library/platform_target.py", "utf8");
  const platformOutput = (await readFile("tests/programs/library/platform_target.out", "utf8")).replace(/\[exit 0\]\n$/, "");
  for (const program of [source, generator, "import json\nprint(json.dumps({'a': [1, 2.5, None]}))\n", platform, null]) {
    // (null: the generator through LLVM, where both frontends give the same refusal)
    const compileAll = () => Promise.all(compilers.map(compile => compile(program ?? generator)));
    const [native, wasm] = await (program === null ? viaLLVM(compileAll) : compileAll());
    assert.equal(wasm.backend, native.backend);
    assert.equal(wasm.refusal, native.refusal);
    for (const artifact of [native, wasm]) assert.equal(await createRunner()(artifact.module, { tools, stdout: output.fd }), 0);
  }
  for (const bad of ["print(unknown_name)\n", "def f(:\n"]) {
    const errors = await Promise.all(compilers.map(compile => compile(bad).then(() => null, error => error)));
    assert.equal(errors[1].code, errors[0].code);
    assert.equal(errors[1].message, errors[0].message);
  }
  assert.equal(await readFile(join(dir, "out"), "utf8"),
    "item α\nitem α\nitem α\n42\nitem α\n42\n" + '{"a": [1, 2.5, null]}\n'.repeat(2) + platformOutput.repeat(2) + "item α\n42\n".repeat(2));
});

// The frontend built as Wasm collects only at the compiler's safe points (wasm/build.sh compiler-wasm):
// a compile that imports logging, which took 1.06 GiB of heap without collecting, collects and stays
// under 200 MiB; and collecting at every safe point (PYSTACHY_GC_STRESS) changes no module it writes
test("the frontend built as Wasm collects at its safe points", {
  skip: !(existsSync("build/wasm/wasm_from_source.wasm") && existsSync("build/wasm/wasm_from_source")) &&
    "wasm/build.sh emitter and compiler-wasm build them",
}, async t => {
  const dir = await mkdtemp(join(tmpdir(), "pystachy-wasm-gc-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  // (the CLI's compile, whose runtime reports its collections under PYSTACHY_GC=stats)
  const compile = async (compiler, name, text, env = {}) => {
    // (snippet_*: a file named for a module it imports would shadow that module)
    const file = join(dir, `snippet_${name}.py`);
    await writeFile(file, text);
    // (no FALLBACK.ll: code mode's compile, which releases the typed IR as the backend consumes it)
    const args = [file, join(dir, `snippet_${name}.${basename(compiler)}.out`)];
    const home = new URL("..", import.meta.url).pathname;
    const options = { env: { ...process.env, PYSTACHY_HOME: home, ...env }, encoding: "utf8" };
    const result = compiler.endsWith(".wasm")
      ? spawnSync(process.execPath, ["--no-warnings", "wasm/run.mjs", compiler, ...args], options)
      : spawnSync(compiler, args, options);
    assert.equal(result.status, 0, result.stderr);
    return { stderr: result.stderr, module: await readFile(args[1]) };
  };
  const logging = 'import logging\nlogging.basicConfig(level=logging.INFO)\nlogging.getLogger("x").info("%d", 1)\nprint("ok")\n';
  const { stderr } = await compile("build/wasm/wasm_from_source.wasm", "logging", logging, { PYSTACHY_GC: "stats" });
  const [, collections, peak] = /gc: (\d+) collections, [\d.]+ ms; heap peak ([\d.]+) MiB/.exec(stderr);
  assert.ok(Number(collections) > 0, stderr);
  assert.ok(Number(peak) < 200, stderr);
  for (const [name, text] of [["tool", source], ["json", "import json\nprint(json.dumps({'a': [1, 2.5, None]}))\n"]]) {
    const stressed = await compile("build/wasm/wasm_from_source.wasm", name, text, { PYSTACHY_GC_STRESS: "1", PYSTACHY_GC: "stats" });
    assert.match(stressed.stderr, /gc: [1-9]\d* collections/);
    const native = await compile("build/wasm/wasm_from_source", name, text);
    assert.deepEqual(stressed.module, native.module);
  }
});

test("both frontends import a snippet's modules from a relative working directory", async t => {
  const dir = await mkdtemp(join(tmpdir(), "pystachy-cwd-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  await writeFile(join(dir, "helper_mod.py"), "def seven() -> int:\n    return 7\n");
  const path = join(dir, "out");
  const output = await open(path, "w");
  t.after(() => output.close());
  const run = createRunner();
  // (the native frontend's process starts there; the Wasm one takes an absolute PWD)
  const cwd = relative(process.cwd(), dir);
  for (const compiler of [undefined, new URL("../build/wasm/wasm_from_source.wasm", import.meta.url).pathname]) {
    const { module } = await createCompiler({ compiler, cwd, fallback: false })("import helper_mod\nprint(helper_mod.seven())\n");
    assert.equal(await run(module, { stdout: output.fd }), 0);
  }
  assert.equal(await readFile(path, "utf8"), "7\n7\n");
});

// tools/test_source_lines.py's executables, directly emitted: the same tracebacks, each frame
// found from the engine's stack (runtime.c, run.mjs) and the module's pystachy.lines section
const traced = `import sys


def divide(a: int, b: int, c: int) -> int:
    x = a // b
    y = a // c
    return x + y


def lookup(d: dict[str, int], k: str) -> int:
    return d[k]


def down(n: int) -> int:
    return down(n + 1) + 1


def chain(k: str) -> int:
    try:
        return lookup({"a": 1}, k)
    finally:
        print("finally")


if sys.argv[1] == "divide":
    print(divide(6, 2, 3))
    print(divide(6, 2, 0))
elif sys.argv[1] == "lookup":
    print(lookup({"a": 1}, "b"))
elif sys.argv[1] == "down":
    print(down(0))
else:
    print(chain("b"))
`;

test("uncaught errors in direct programs print CPython's tracebacks", async t => {
  const dir = await mkdtemp(join(tmpdir(), "pystachy-traceback-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const cases = {
    divide: [[[27, "<module>", "print(divide(6, 2, 0))"], [6, "divide", "y = a // c"]],
      "ZeroDivisionError: integer division or modulo by zero"],
    lookup: [[[29, "<module>", 'print(lookup({"a": 1}, "b"))'], [11, "lookup", "return d[k]"]], "KeyError: 'b'"],
    down: [[[31, "<module>", "print(down(0))"], ...Array(3).fill([15, "down", "return down(n + 1) + 1"])],
      "RecursionError: maximum recursion depth exceeded"],
    chain: [[[33, "<module>", 'print(chain("b"))'], [20, "chain", 'return lookup({"a": 1}, k)'],
      [11, "lookup", "return d[k]"]], "KeyError: 'b'"],
  };
  for (const [name, text] of [["try", traced], ["plain", traced.replace("    try:\n", '    if k == "":\n').replace("    finally:\n", "    else:\n")]]) {
    const path = join(dir, `${name}.py`), wasm = join(dir, `${name}.wasm`);
    await writeFile(path, text);
    const build = spawnSync("wasm/build.sh", ["direct", path, wasm], { encoding: "utf8" });
    assert.equal(build.status, 0, build.stderr);
    for (const [arg, [frames, last]] of Object.entries(cases)) {
      if (name === "plain" && arg === "chain") continue;
      const run = spawnSync(process.execPath, ["--no-warnings", "wasm/run.mjs", wasm, arg], { encoding: "utf8" });
      const expected = ["Traceback (most recent call last):"];
      for (const [line, fn, source] of frames) expected.push(`  File "${path}", line ${line}, in ${fn}`, `    ${source}`);
      if (arg === "down") expected.push("  [Previous line repeated 996 more times]");
      assert.equal(run.status, 1, run.stderr);
      assert.equal(run.stderr, [...expected, last, ""].join("\n"), `${name} ${arg}`);
    }
  }
  // a code mode snippet has no file whose lines it could show
  const err = await open(join(dir, "err"), "w");
  t.after(() => err.close());
  const snippet = "def f(x: int) -> int:\n    return 10 // x\n\nprint(f(0))\n";
  assert.equal(await createCodeMode({ fallback: false })(snippet, { stderr: err.fd }), 1);
  assert.equal(await readFile(join(dir, "err"), "utf8"), 'Traceback (most recent call last):\n  File "<codemode>.py", line 4, in <module>\n  File "<codemode>.py", line 2, in f\nZeroDivisionError: integer division or modulo by zero\n');
});

test("tools may answer with promises on both routes", async t => {
  const dir = await mkdtemp(join(tmpdir(), "pystachy-async-tools-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const out = join(dir, "out"), err = join(dir, "err");
  const stdout = await open(out, "w"), stderr = await open(err, "w");
  t.after(() => Promise.all([stdout.close(), stderr.close()]));
  const program = `from codemode import call
print(call("lookup", "a") + call("lookup", "b"))
`;
  const lookup = key => new Promise(resolve => setTimeout(() => resolve(key.toUpperCase()), 5));
  const run = createRunner();
  for (const route of ["direct", "llvm"]) {
    const { module, backend } = await (route === "direct" ? createCompiler()(program) : viaLLVM(() => createCompiler()(program)));
    assert.equal(backend, route);
    const options = tool => ({ tools: new Map([["lookup", tool]]), stdout: stdout.fd, stderr: stderr.fd });
    assert.equal(await run(module, { ...options(lookup), executionTimeoutMs: 5000 }), 0);
    assert.equal(await run(module, options(async () => { throw new Error("async tool failed"); })), 134);
    await assert.rejects(run(module, { ...options(() => new Promise(() => {})), executionTimeoutMs: 50 }),
      { code: "ERR_SCRIPT_EXECUTION_TIMEOUT" });
  }
  assert.equal(await readFile(out, "utf8"), "AB\nAB\n");
  assert.equal(await readFile(err, "utf8"), "wasm trap: async tool failed\n".repeat(2));
});
