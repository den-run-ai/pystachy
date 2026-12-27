// The code mode hosts without Node (web.mjs, web_worker.mjs, wasi.mjs): under Node, then in
// Chromium where Playwright is installed. Needs wasm/build.sh runtime-wasm and compiler-wasm.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { extname, join } from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";
import { bundle } from "./bundle.mjs";
import { createWebCodeMode, unbundle } from "./web.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const runtime = readFileSync(join(root, "build/wasm/runtime.wasm"));
const compiler = readFileSync(join(root, "build/wasm/wasm_from_source.wasm"));
const library = bundle();
const decoder = new TextDecoder();

// The README's examples and what they print; each also runs in Chromium below.
const issues = 'from codemode import call\nstates = call("issues", "pystachy").split("\\n")\nprint("open", states.count("open"))\n';
const lookup = 'from codemode import call\nprint(call("lookup", "id"))';
// A WASI command that exits with status 7, to run from bytes or a URL
const name = (text) => [text.length, ...new TextEncoder().encode(text)];
const section = (id, body) => [id, body.length, ...body];
const exit7 = Uint8Array.from([0, 97, 115, 109, 1, 0, 0, 0,
  ...section(1, [2, 0x60, 1, 0x7f, 0, 0x60, 0, 0]),
  ...section(2, [1, ...name("wasi_snapshot_preview1"), ...name("proc_exit"), 0, 0]),
  ...section(3, [1, 1]), ...section(5, [1, 0, 1]),
  ...section(7, [2, ...name("memory"), 2, 0, ...name("_start"), 0, 1]),
  ...section(10, [1, 6, 0, 0x41, 7, 0x10, 0, 0x0b])]);

async function captured(mode, source, options = {}) {
  let out = "", err = "";
  const status = await mode.codeMode(source, {
    ...options, stdout: (b) => { out += decoder.decode(b); }, stderr: (b) => { err += decoder.decode(b); },
  });
  return { status, out, err };
}

test("the library bundle holds lib's Python files", () => {
  const files = unbundle(library);
  assert.deepEqual(files.get("json.py"), new Uint8Array(readFileSync(join(root, "lib/json.py"))));
  assert.ok(files.has("codemode.py"));
  assert.ok([...files.keys()].every((path) => path.endsWith(".py") && !path.startsWith("/")));
  assert.throws(() => unbundle(new TextEncoder().encode("PYSTACHY-LIB 1\njson.py\n99\nshort")), /invalid size/);
});

test("web code mode compiles and runs snippets with tools, files and stdio", async () => {
  const mode = createWebCodeMode({ runtime, compiler, library });
  assert.deepEqual(await captured(mode, issues, { tools: new Map([["issues", () => "closed\nopen\nopen"]]) }),
    { status: 0, out: "open 2\n", err: "" });
  const module = await mode.compile(lookup);
  for (const reply of ["first", "second"]) {
    let out = "";
    assert.equal(await mode.run(module, { tools: new Map([["lookup", () => reply]]), stdout: (b) => { out += decoder.decode(b); } }), 0);
    assert.equal(out, `${reply}\n`);
  }
  // a generator, json and the program's arguments, environment and stdin
  const generator = 'import json, os, sys\ndef values():\n    yield 1\n    print("resumed")\n    yield 2\n'
    + 'for v in values():\n    print(v)\nprint(json.dumps({"n": [1, 2]}), sys.argv[1:], os.getenv("MODE"), sys.stdin.readline().strip())\n';
  assert.deepEqual(await captured(mode, generator, { args: ["program", "a1"], env: { MODE: "web" }, stdin: "line\nmore\n" }),
    { status: 0, out: '1\nresumed\n2\n{"n": [1, 2]} [\'a1\'] web line\n', err: "" });
  // files in memory: the host's are read, and what the program writes the host sees
  const files = new Map([["/data/in.txt", new TextEncoder().encode("3\n4\n")]]);
  const io = 'import os\nwith open("/data/in.txt") as f:\n    n = sum(int(line) for line in f)\nwith open("/data/out.txt", "w") as f:\n    f.write(str(n))\n'
    + 'print(sorted(os.listdir("/data")), os.path.exists("/missing"))\n';
  assert.deepEqual(await captured(mode, io, { files }), { status: 0, out: "['in.txt', 'out.txt'] False\n", err: "" });
  assert.equal(decoder.decode(files.get("/data/out.txt")), "7");
  // an uncaught exception (with CPython's traceback: a snippet has no file to show lines of), sys.exit
  // and a tool that throws (a trap, as under Node)
  assert.deepEqual(await captured(mode, 'raise ValueError("bad")\n'), {
    status: 1, out: "", err: 'Traceback (most recent call last):\n  File "<codemode>.py", line 1, in <module>\nValueError: bad\n',
  });
  assert.equal((await captured(mode, "import sys\nsys.exit(5)\n")).status, 5);
  const trapped = await captured(mode, 'from codemode import call\ncall("t", "")\n', { tools: new Map([["t", () => { throw new Error("tool failed"); }]]) });
  assert.equal(trapped.status, 134);
  assert.match(trapped.err, /wasm trap: tool failed/);
});

test("a memory limit ends a web program that outgrows it", async () => {
  const mode = createWebCodeMode({ runtime, compiler, library });
  const big = "xs = [i for i in range(20_000_000)]\nprint(len(xs))\n";
  assert.deepEqual(await captured(mode, big, { memoryLimit: 64 << 20 }), { status: 1, out: "", err: "MemoryError\n" });
  assert.deepEqual(await captured(mode, 'print("fits")', { memoryLimit: 32 << 20 }), { status: 0, out: "fits\n", err: "" });
  await assert.rejects(captured(mode, 'print("fits")', { memoryLimit: 1 << 20 }), { code: "ERR_OUT_OF_RANGE" });
  // the compiler's memory has its own limit and its own report: the MemoryError alone that the
  // compiler writes past it would read as the program's (logging's compile keeps more than 64 MiB live)
  const small = createWebCodeMode({ runtime, compiler, library, compileMemoryLimit: 64 << 20 });
  await assert.rejects(small.compile('import logging\nlogging.getLogger("x").warning("w")\n'), {
    code: 1, warnings: "",
    message: /^pystachy: error: the compiler ran out of memory compiling the snippet: its limit is 67108864 bytes, which the host's compileMemoryLimit /,
  });
  assert.deepEqual(await captured(small, 'print("fits")'), { status: 0, out: "fits\n", err: "" });
});

test("in-memory files are distinct inodes that outlive their names", async () => {
  const mode = createWebCodeMode({ runtime, compiler, library });
  const files = new Map([["/a.txt", new TextEncoder().encode("a")], ["/b.txt", new TextEncoder().encode("b")]]);
  const source = 'import os, shutil\nprint(os.path.samefile("/a.txt", "/b.txt"), os.path.samefile("/a.txt", "/a.txt"))\n'
    + 'shutil.copyfile("/a.txt", "/b.txt")\nprint(open("/b.txt").read())\n'
    + 'f = open("/a.txt")\nos.remove("/a.txt")\nprint(os.path.exists("/a.txt"))\n'
    + 'with open("/a.txt", "w") as g:\n    g.write("new")\nprint(f.read(), open("/a.txt").read())\nf.close()\n'
    + 'w = open("/c.txt", "w")\nos.remove("/c.txt")\nw.write("gone")\nw.close()\nprint(os.path.exists("/c.txt"))\n';
  assert.deepEqual(await captured(mode, source, { files }), { status: 0, out: "False True\na\nFalse\na new\nFalse\n", err: "" });
  assert.deepEqual([...files.keys()].sort(), ["/a.txt", "/b.txt"]);
  assert.equal(decoder.decode(files.get("/a.txt")), "new");
});

test("an engine without V8's stack API reports an exception with no frames", async (t) => {
  const mode = createWebCodeMode({ runtime, compiler, library });
  const module = await mode.compile("def f(x: int) -> int:\n    return 10 // x\n\nprint(f(0))\n");
  const capture = Error.captureStackTrace;
  t.after(() => { Error.captureStackTrace = capture; });
  const last = "ZeroDivisionError: integer division or modulo by zero\n";
  let err = "";
  assert.equal(await mode.run(module, { stderr: (b) => { err += decoder.decode(b); } }), 1);
  assert.equal(err, `Traceback (most recent call last):\n  File "<codemode>.py", line 4, in <module>\n  File "<codemode>.py", line 2, in f\n${last}`);
  delete Error.captureStackTrace; // (as in Firefox or Safari)
  err = "";
  assert.equal(await mode.run(module, { stderr: (b) => { err += decoder.decode(b); } }), 1);
  assert.equal(err, last);
});

test("web compilation reports errors and refusals", async () => {
  const mode = createWebCodeMode({ runtime, compiler, library: unbundle(library) });
  await assert.rejects(mode.compile("print(unknown_name)\n"), { code: 1, message: /unknown_name/ });
  await assert.rejects(mode.compile("def broken(:\n"), { code: 1 });
  // (a refusal: WASM_DIRECT=0 refuses every module; there is no LLVM here)
  const refusing = createWebCodeMode({ runtime, compiler, library, compilerEnv: { WASM_DIRECT: "0" } });
  await assert.rejects(refusing.compile("print(1)\n"), { code: 3, message: /refused: WASM_DIRECT=0/ });
  // dynamic Any and promoting ints are emitted
  assert.deepEqual(await captured(mode, "# pystachy: python-int\nprint(2 ** 100)\n"), { status: 0, out: "1267650600228229401496703205376\n", err: "" });
  await assert.rejects(mode.compile(new TextEncoder().encode("print(1)")), TypeError);
  await assert.rejects(mode.run(await mode.compile("print(1)\n"), { files: {} }), TypeError);
  // (a file's contents are bytes: a string would trap the program at its first read)
  await assert.rejects(mode.codeMode('print(open("/in.txt").read())\n', { files: new Map([["/in.txt", "text"]]) }),
    { name: "TypeError", message: "files: the contents of /in.txt must be a Uint8Array (for text, new TextEncoder().encode(text))" });
});

test("compilerStderr receives what the compiler writes, also when it succeeds", async () => {
  const chunks = [];
  const mode = createWebCodeMode({
    runtime, compiler, library, compilerEnv: { PYSTACHY_TIMING: "1" }, compilerStderr: (b) => chunks.push(decoder.decode(b)),
  });
  assert.deepEqual(await captured(mode, "print(1)\n"), { status: 0, out: "1\n", err: "" });
  const stages = chunks.join("").split("\n").filter((line) => line.startsWith("pystachy-timing\t")).map((line) => line.split("\t")[1]);
  for (const stage of ["program.wasm.code", "program.wasm", "program.attempt"]) assert.ok(stages.includes(stage), stages.join(" "));
  // warnings and an error's message are the compiler's lines of those kinds: not its timing
  // records, which only compilerStderr sees, and a failed compilation's warnings are its error's
  assert.equal((await mode.compileWithWarnings("print(1)\n")).warnings, "");
  const misplaced = "x = 1\n# pystachy: dynamic-any\nprint(x)\n";
  const warned = await mode.compileWithWarnings(misplaced);
  assert.match(warned.warnings, /^<codemode>\.py:2: warning: '# pystachy: dynamic-any' has no effect here: [^\n]*\n$/);
  await assert.rejects(mode.compileWithWarnings(misplaced + "print(unknown_name)\n"),
    { code: 1, message: "<codemode>.py:4: error: name 'unknown_name' is not defined", warnings: warned.warnings });
  await assert.rejects(mode.compile("print(unknown_name)\n"),
    { code: 1, message: "<codemode>.py:1: error: name 'unknown_name' is not defined", warnings: "" });
  assert.throws(() => createWebCodeMode({ runtime, compiler, library, compilerStderr: "log" }), TypeError);
});

// A Chromium page that serves what wasm/build.sh web writes, cross-origin isolated if asked;
// undefined (the test skipped) where Playwright is not installed.
async function chromiumPage(t, isolated) {
  const load = createRequire(import.meta.url);
  let chromium, channel;
  try {
    ({ chromium } = load("playwright"));
  } catch {
    try {
      // (playwright-core brings no browser: the host's Chrome, which CI's runner image has)
      ({ chromium } = load("playwright-core"));
      channel = "chrome";
    } catch {
      t.skip("Playwright is not installed");
      return undefined;
    }
  }
  const types = { ".mjs": "text/javascript", ".wasm": "application/wasm", ".bundle": "application/octet-stream" };
  const served = new Map([
    ["/runtime.wasm", runtime], ["/compiler.wasm", compiler], ["/lib.bundle", library],
    ...["web.mjs", "web_worker.mjs", "wasi.mjs", "link.mjs", "tools.mjs"].map((f) => [`/${f}`, readFileSync(join(root, "wasm", f))]),
    ["/exit7.wasm", Buffer.from(exit7)], ["/", Buffer.from("<!doctype html><title>code mode</title>")],
  ]);
  const isolation = isolated ? { "cross-origin-opener-policy": "same-origin", "cross-origin-embedder-policy": "require-corp" } : {};
  const server = createServer((request, response) => {
    const body = served.get(new URL(request.url, "http://localhost").pathname);
    if (body === undefined) return response.writeHead(404).end();
    response.writeHead(200, { "content-type": types[extname(request.url)] ?? "text/html", ...isolation }).end(body);
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const browser = await chromium.launch(channel === undefined ? {} : { channel });
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  return page;
}

test("web code mode runs in Chromium", async (t) => {
  const page = await chromiumPage(t, false);
  if (page === undefined) return;
  const results = await page.evaluate(async ({ issues, lookup }) => {
    const { createWebCodeMode } = await import("/web.mjs");
    const mode = createWebCodeMode({ runtime: "/runtime.wasm", compiler: "/compiler.wasm", library: "/lib.bundle" });
    const decoder = new TextDecoder();
    const out = [];
    const write = (b) => out.push(decoder.decode(b));
    const first = await mode.codeMode(issues, { tools: new Map([["issues", () => "closed\nopen\nopen"]]), stdout: write });
    const module = await mode.compile(lookup);
    const second = await mode.run(module, { tools: new Map([["lookup", () => "first"]]), stdout: write });
    let error;
    try {
      await mode.compile("print(unknown_name)\n");
    } catch (e) {
      error = e.code;
    }
    const raised = await mode.codeMode('raise KeyError("k")\n', { stderr: write });
    // (worker code mode needs shared memory, which this page, not cross-origin isolated, lacks)
    let workers;
    try {
      (await import("/web_worker.mjs")).createWorkerCodeMode({ runtime: "/runtime.wasm", compiler: "/compiler.wasm", library: "/lib.bundle" });
    } catch (e) {
      workers = e.message;
    }
    return { statuses: [first, second, raised], out: out.join(""), error, isolated: globalThis.crossOriginIsolated, workers };
  }, { issues, lookup });
  assert.deepEqual(results, {
    statuses: [0, 0, 1], error: 1, isolated: false,
    workers: "worker code mode needs a cross-origin isolated page (COOP same-origin, COEP require-corp) for SharedArrayBuffer",
    out: "open 2\nfirst\nTraceback (most recent call last):\n  File \"<codemode>.py\", line 1, in <module>\nKeyError: 'k'\n",
  });
});

test("worker code mode runs guests off the page in Chromium", async (t) => {
  const page = await chromiumPage(t, true);
  if (page === undefined) return;
  const results = await page.evaluate(async ({ issues, lookup }) => {
    const { createWorkerCodeMode } = await import("/web_worker.mjs");
    const mode = createWorkerCodeMode({ runtime: "/runtime.wasm", compiler: "/compiler.wasm", library: "/lib.bundle" });
    const decoder = new TextDecoder();
    const capture = async (source, options = {}) => {
      let out = "", err = "";
      const status = await mode.codeMode(source, {
        ...options, stdout: (b) => { out += decoder.decode(b); }, stderr: (b) => { err += decoder.decode(b); },
      });
      return { status, out, err };
    };
    const later = (value, ms = 10) => new Promise((resolve) => setTimeout(() => resolve(value), ms));
    const failure = (promise) => promise.then(() => "resolved", (e) => e.code ?? e.message);
    const r = {};
    r.issues = await capture(issues, { tools: new Map([["issues", () => "closed\nopen\nopen"]]) });
    // a tool's promise, a reply past the reply buffer's first 64 KiB, and lookups the guest waits for
    r.lookups = await capture('from codemode import call\nprint(call("lookup", "a") + call("lookup", "b"), len(call("big", "")))\n', {
      tools: new Map([["lookup", (key) => later(key.toUpperCase())], ["big", () => "é".repeat(100_000)]]),
    });
    r.rejected = await capture(lookup, { tools: new Map([["lookup", async () => { throw new Error("async tool failed"); }]]) });
    r.invalid = await capture(lookup, { tools: new Map([["lookup", async () => 42]]) });
    // a reply that starts with U+FEFF keeps it
    r.bom = await capture('from codemode import call\nprint(len(call("bom", "")))\n', { tools: new Map([["bom", () => "\ufeffx"]]) });
    // a program given as a URL object, a URL relative to the page, or bytes
    const bytes = new Uint8Array(await (await fetch("/exit7.wasm")).arrayBuffer());
    r.programs = [await mode.run(new URL("/exit7.wasm", location.href)), await mode.run("exit7.wasm"), await mode.run(bytes)];
    // files come back changed, and argv, env and stdin reach the program
    const files = new Map([["/data/in.txt", new TextEncoder().encode("3\n4\n")]]);
    const io = 'import os, sys\nwith open("/data/in.txt") as f:\n    n = sum(int(line) for line in f)\n'
      + 'with open("/data/out.txt", "w") as f:\n    f.write(str(n))\nprint(sys.argv[1:], os.getenv("MODE"), sys.stdin.readline().strip())\n';
    r.io = await capture(io, { files, args: ["program", "a1"], env: { MODE: "worker" }, stdin: "line\n" });
    r.written = decoder.decode(files.get("/data/out.txt"));
    // the page keeps running while a guest computes, and a deadline ends a loop or a pending tool
    let ticks = 0;
    const ticker = setInterval(() => ticks++, 5);
    const spin = await mode.compile("n = 0\nfor i in range(30_000_000):\n    n += i & 3\nprint(n)\n");
    r.spin = await mode.run(spin);
    clearInterval(ticker);
    r.ticked = ticks > 3;
    r.loop = await failure(mode.codeMode("while True:\n    pass\n", { executionTimeoutMs: 100 }));
    r.pending = await failure(mode.codeMode(lookup, { tools: new Map([["lookup", () => new Promise(() => {})]]), executionTimeoutMs: 100 }));
    r.after = await capture(lookup, { tools: new Map([["lookup", () => "again"]]) });
    r.compileError = await failure(mode.compile("print(unknown_name)\n"));
    r.memory = await capture("xs = [i for i in range(20_000_000)]\n", { memoryLimit: 64 << 20 });
    mode.close();
    return r;
  }, { issues, lookup });
  assert.deepEqual(results, {
    issues: { status: 0, out: "open 2\n", err: "" },
    lookups: { status: 0, out: "AB 100000\n", err: "" },
    rejected: { status: 134, out: "", err: "wasm trap: async tool failed\n" },
    invalid: { status: 134, out: "", err: "wasm trap: tool lookup must return a Unicode string\n" },
    bom: { status: 0, out: "2\n", err: "" }, programs: [7, 7, 7],
    io: { status: 0, out: "['a1'] worker line\n", err: "" },
    written: "7",
    spin: 0, ticked: true,
    loop: "ERR_SCRIPT_EXECUTION_TIMEOUT", pending: "ERR_SCRIPT_EXECUTION_TIMEOUT",
    after: { status: 0, out: "again\n", err: "" },
    compileError: 1,
    memory: { status: 1, out: "", err: "MemoryError\n" },
  });
});

test("worker code mode runs guests on Node's worker threads", async () => {
  const { createWorkerCodeMode } = await import("./web_worker.mjs");
  const mode = createWorkerCodeMode({ runtime, compiler, library });
  try {
    const later = (value) => new Promise((resolve) => setTimeout(() => resolve(value), 10));
    assert.deepEqual(await captured(mode, issues, { tools: new Map([["issues", () => later("closed\nopen\nopen")]]) }),
      { status: 0, out: "open 2\n", err: "" });
    await assert.rejects(mode.codeMode("while True:\n    pass\n", { executionTimeoutMs: 100 }), { code: "ERR_SCRIPT_EXECUTION_TIMEOUT" });
    assert.deepEqual(await captured(mode, lookup, { tools: new Map([["lookup", () => "again"]]) }), { status: 0, out: "again\n", err: "" });
    // an output callback that throws rejects the run with its error, and the host goes on
    const boom = () => { throw new Error("boom"); };
    await assert.rejects(mode.codeMode('print("x")\n', { stdout: boom }), /^Error: boom$/);
    await assert.rejects(mode.codeMode('import sys\nsys.stderr.write("x")\n', { stderr: boom }), /^Error: boom$/);
    assert.deepEqual(await captured(mode, lookup, { tools: new Map([["lookup", () => "after"]]) }), { status: 0, out: "after\n", err: "" });
    // a file's contents are bytes: a string is refused on this thread, before a worker has the run
    await assert.rejects(mode.codeMode('print(open("/in.txt").read())\n', { files: new Map([["/in.txt", "text"]]) }),
      { name: "TypeError", message: "files: the contents of /in.txt must be a Uint8Array (for text, new TextEncoder().encode(text))" });
    // a reply that starts with U+FEFF keeps it; a program given as bytes or a file: URL
    assert.deepEqual(await captured(mode, 'from codemode import call\nprint(len(call("bom", "")))\n', { tools: new Map([["bom", () => "\ufeffx"]]) }),
      { status: 0, out: "2\n", err: "" });
    const dir = mkdtempSync(join(tmpdir(), "pystachy-web-"));
    try {
      writeFileSync(join(dir, "exit7.wasm"), exit7);
      assert.deepEqual([await mode.run(exit7), await mode.run(pathToFileURL(join(dir, "exit7.wasm")))], [7, 7]);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  } finally {
    mode.close();
  }
});

test("worker code mode runs in a Node host given its script as a string", () => {
  // (Node rejects --input-type, -e and -p in a worker that runs a file: the host leaves them out)
  const href = (name) => JSON.stringify(new URL(name, import.meta.url).href);
  const path = (name) => JSON.stringify(join(root, "build/wasm", name));
  const script = `import { readFileSync } from "node:fs";
const { createWorkerCodeMode } = await import(${href("./web_worker.mjs")});
const { bundle } = await import(${href("./bundle.mjs")});
const mode = createWorkerCodeMode({
  runtime: readFileSync(${path("runtime.wasm")}), compiler: readFileSync(${path("wasm_from_source.wasm")}), library: bundle(),
});
const status = await mode.codeMode('print("from a string")\\n', { stdout: (bytes) => process.stdout.write(bytes) });
mode.close();
console.log("status", status);
`;
  for (const options of [["--input-type=module", "-e"], ["--input-type", "module", "--eval"]]) {
    const result = spawnSync(process.execPath, [...options, script], { encoding: "utf8" });
    assert.deepEqual([result.stdout, result.stderr], ["from a string\nstatus 0\n", ""], options.join(" "));
  }
});

test("warm(count) readies that many worker threads, idle ones first", async () => {
  const { createWorkerCodeMode } = await import("./web_worker.mjs");
  // (each worker's script records its start before it serves: a worker answers only after that)
  const dir = mkdtempSync(join(tmpdir(), "pystachy-web-"));
  const log = join(dir, "starts");
  writeFileSync(log, "");
  writeFileSync(join(dir, "start.mjs"), `import { appendFileSync } from "node:fs";
appendFileSync(${JSON.stringify(log)}, "x");
await import(${JSON.stringify(new URL("./web_worker.mjs", import.meta.url).href)});
`);
  const started = () => readFileSync(log, "utf8").length;
  const mode = createWorkerCodeMode({ runtime, compiler, library, script: pathToFileURL(join(dir, "start.mjs")) });
  try {
    await mode.warm(2);
    assert.equal(started(), 2);
    // two calls at once take the two warmed workers, and warming again reuses one
    const calls = await Promise.all(["a", "b"].map((x) => captured(mode, `print("${x}")\n`)));
    assert.deepEqual(calls, [{ status: 0, out: "a\n", err: "" }, { status: 0, out: "b\n", err: "" }]);
    await mode.warm();
    assert.equal(started(), 2);
    await assert.rejects(mode.warm(0), { code: "ERR_OUT_OF_RANGE" });
  } finally {
    mode.close();
    rmSync(dir, { recursive: true, force: true });
  }
});
