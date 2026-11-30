// The code mode host without Node (web.mjs, wasi.mjs): under Node, then in Chromium where Playwright
// is installed. Needs wasm/build.sh runtime-wasm and compiler-wasm.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { extname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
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
  // (the direct emitter refuses a module that opts in to dynamic Any, #1746; no LLVM here)
  await assert.rejects(mode.compile("# pystachy: dynamic-any\nprint(1)\n"), { code: 3, message: /refused/ });
  await assert.rejects(mode.compile(new TextEncoder().encode("print(1)")), TypeError);
  await assert.rejects(mode.run(await mode.compile("print(1)\n"), { files: {} }), TypeError);
});

test("web code mode runs in Chromium", async (t) => {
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
      return;
    }
  }
  const types = { ".mjs": "text/javascript", ".wasm": "application/wasm", ".bundle": "application/octet-stream" };
  const served = new Map([
    ["/runtime.wasm", runtime], ["/compiler.wasm", compiler], ["/lib.bundle", library],
    ...["web.mjs", "wasi.mjs", "link.mjs", "tools.mjs"].map((f) => [`/${f}`, readFileSync(join(root, "wasm", f))]),
    ["/", Buffer.from("<!doctype html><title>code mode</title>")],
  ]);
  const server = createServer((request, response) => {
    const body = served.get(new URL(request.url, "http://localhost").pathname);
    if (body === undefined) return response.writeHead(404).end();
    response.writeHead(200, { "content-type": types[extname(request.url)] ?? "text/html" }).end(body);
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const browser = await chromium.launch(channel === undefined ? {} : { channel });
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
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
    return { statuses: [first, second, raised], out: out.join(""), error, isolated: globalThis.crossOriginIsolated };
  }, { issues, lookup });
  assert.deepEqual(results, {
    statuses: [0, 0, 1], error: 1, isolated: false,
    out: "open 2\nfirst\nTraceback (most recent call last):\n  File \"<codemode>.py\", line 1, in <module>\nKeyError: 'k'\n",
  });
});
