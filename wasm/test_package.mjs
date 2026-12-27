// The code mode package (wasm/package.mjs): its files, checksums and manifest, and its entry point
// (wasm/package/index.mjs) loaded from the package alone, under Node with and without worker
// threads, as npm installs it, then in Chromium where Playwright is installed. Needs
// wasm/build.sh runtime-wasm and compiler-wasm.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { extname, join, relative } from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";
import vm from "node:vm";
import { expectedRejections, runSnippets } from "../tests/codemode/run.mjs";
import { HOSTS, checkPackage, distTag, packageVersion, stripped, writePackage } from "./package.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const dir = mkdtempSync(join(tmpdir(), "pystachy-package-"));
process.on("exit", () => rmSync(dir, { recursive: true, force: true }));
const manifest = writePackage(dir);
const { createCodeMode, artifacts, workersAvailable } = await import(pathToFileURL(join(dir, "index.mjs")).href);

// The package README's example and what it prints
const issues = 'from codemode import call\nstates = call("issues", "pystachy").split("\\n")\nprint("open", states.count("open"))\n';

test("the package holds its files, their checksums and a manifest", () => {
  const listed = readdirSync(dir).sort();
  assert.deepEqual(listed, manifest.files);
  for (const name of ["index.mjs", "runtime.wasm", "compiler.wasm", "lib.bundle", "LICENSE", "THIRD_PARTY_NOTICES", ...HOSTS]) {
    assert.ok(listed.includes(name), name);
  }
  const sums = readFileSync(join(dir, "SHA256SUMS"), "utf8").trimEnd().split("\n").map((line) => line.split("  "));
  assert.deepEqual(sums.map(([, name]) => name), listed.filter((name) => name !== "SHA256SUMS"));
  for (const [sum, name] of sums) assert.equal(createHash("sha256").update(readFileSync(join(dir, name))).digest("hex"), sum, name);
  const json = JSON.parse(readFileSync(join(dir, "package.json"), "utf8"));
  assert.equal(json.version, packageVersion());
  assert.equal(`v${json.version}`, readFileSync(join(root, "VERSION"), "utf8").trim());
  assert.equal(json.private, undefined); // (published to npm by the Release workflow)
  assert.equal(json.exports["."], "./index.mjs");
  assert.equal(artifacts.compiler.href, pathToFileURL(join(dir, "compiler.wasm")).href);
});

test("the package's modules hold no debug or name sections", async () => {
  for (const [name, built] of [["runtime.wasm", "runtime.wasm"], ["compiler.wasm", "wasm_from_source.wasm"]]) {
    const bytes = readFileSync(join(dir, name));
    const module = await WebAssembly.compile(bytes);
    const custom = WebAssembly.Module.customSections;
    assert.equal(custom(module, "name").length, 0, name);
    assert.equal(custom(module, ".debug_info").length, 0, name);
    // the same module otherwise: the same imports and exports, from fewer bytes
    const original = await WebAssembly.compile(readFileSync(join(root, "build/wasm", built)));
    assert.deepEqual(WebAssembly.Module.imports(module), WebAssembly.Module.imports(original));
    assert.deepEqual(WebAssembly.Module.exports(module), WebAssembly.Module.exports(original));
    assert.ok(bytes.length < readFileSync(join(root, "build/wasm", built)).length, name);
  }
  assert.throws(() => stripped(new Uint8Array([1, 2, 3, 4, 5, 6, 7, 8])), /not a Wasm module/);
});

for (const workers of [true, false]) {
  test(`createCodeMode runs snippets from the package ${workers ? "on worker threads" : "on this thread"}`, async () => {
    const codeMode = createCodeMode({ workers });
    try {
      assert.equal(codeMode.threaded, workers);
      const answer = () => "closed\nopen\nopen";
      const tools = new Map([["issues", workers ? async () => answer() : answer]]);
      assert.deepEqual(await codeMode.execute(issues, { tools }), { status: 0, stdout: "open 2\n", stderr: "" });
      // a compile error resolves, with the error of the attempt with dynamic Any as stderr and
      // what the compiler warned of before it, the fallback's retry that names the first error,
      // as warnings
      assert.deepEqual(await codeMode.execute("print(unknown_name)\n"), {
        status: 1, stdout: "", stderr: "<codemode>.py:1: error: name 'unknown_name' is not defined\n",
        warnings: "pystachy: warning: retrying with <codemode>.py compiled with dynamic Any, as if it began with '# pystachy: dynamic-any'"
          + " (<codemode>.py:1: name 'unknown_name' is not defined)\n",
      });
      // an uncaught exception, stdin, and multibyte output split across writes
      assert.deepEqual(await codeMode.execute('import sys\nprint(sys.stdin.readline().strip() + "é" * 3000)\nraise KeyError("k")\n', { stdin: "in\n" }), {
        status: 1, stdout: `in${"é".repeat(3000)}\n`,
        stderr: "Traceback (most recent call last):\n  File \"<codemode>.py\", line 3, in <module>\nKeyError: 'k'\n",
      });
      assert.deepEqual(await codeMode.execute("xs = [i for i in range(20_000_000)]\n", { memoryLimit: 64 << 20 }),
        { status: 1, stdout: "", stderr: "MemoryError\n" });
      if (workers) {
        // deep recursion on the worker's large stack, and a deadline
        const deep = "import sys\nsys.setrecursionlimit(100000)\ndef f(n: int) -> int:\n    return n if n == 0 else 1 + f(n - 1)\nprint(f(50000))\n";
        assert.deepEqual(await codeMode.execute(deep), { status: 0, stdout: "50000\n", stderr: "" });
        await assert.rejects(codeMode.execute("while True:\n    pass\n", { executionTimeoutMs: 100 }), { code: "ERR_SCRIPT_EXECUTION_TIMEOUT" });
      } else {
        assert.throws(() => codeMode.run(new WebAssembly.Module(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0])), { executionTimeoutMs: 100 }), /worker threads/);
      }
      await assert.rejects(codeMode.execute(issues, { stdout: () => {} }), TypeError);
    } finally {
      codeMode.close();
    }
  });
}

// files maps absolute paths to bytes, each a Uint8Array. A string, which trapped the program at
// its first read ("wasm trap: data.subarray is not a function"), is refused when the call is made,
// as is a wider typed array, whose elements were each read as one byte; another typed array of
// single bytes, including one of another realm, which instanceof does not recognize, is read
test("a files value that is not a Uint8Array rejects with a TypeError that names its path", async () => {
  const reads = 'with open("/data/in.txt") as f:\n    print(f.read().strip())\nwith open("/data/out.txt", "w") as f:\n    f.write("written")\n';
  const text = (string) => new TextEncoder().encode(string);
  const refused = {
    name: "TypeError", message: "files: the contents of /data/in.txt must be a Uint8Array (for text, new TextEncoder().encode(text))",
  };
  for (const workers of [true, false]) {
    const codeMode = createCodeMode({ workers });
    try {
      const files = new Map([["/data/in.txt", text("hello\n")]]);
      assert.deepEqual(await codeMode.execute(reads, { files }), { status: 0, stdout: "hello\n", stderr: "" });
      assert.deepEqual([...files], [["/data/in.txt", text("hello\n")], ["/data/out.txt", text("written")]]);
      const module = await codeMode.compile(reads);
      for (const value of [vm.runInNewContext("new Uint8Array([104, 105, 10])"), new Uint8ClampedArray([104, 105, 10]),
        new Int8Array([104, 105, 10]), Buffer.from("hi\n")]) {
        const given = new Map([["/data/in.txt", value]]);
        assert.deepEqual(await codeMode.execute(reads, { files: given }), { status: 0, stdout: "hi\n", stderr: "" });
        assert.deepEqual(given.get("/data/out.txt"), text("written"));
      }
      for (const value of ["hello\n", text("hello\n").buffer, new DataView(text("hello\n").buffer), new Uint16Array([104, 105]),
        [104, 105], undefined]) {
        const bad = () => new Map([["/data/ok.txt", text("ok")], ["/data/in.txt", value]]);
        await assert.rejects(codeMode.execute(reads, { files: bad() }), refused);
        await assert.rejects(codeMode.run(module, { files: bad() }), refused);
        await assert.rejects(codeMode.codeMode(reads, { files: bad() }), refused);
      }
      // (before any compile: a snippet that does not compile makes no difference)
      await assert.rejects(codeMode.execute("print(unknown_name)\n", { files: new Map([["/data/in.txt", "hello\n"]]) }), refused);
      await assert.rejects(codeMode.execute(reads, { files: {} }), { name: "TypeError", message: "files must be a Map of absolute paths to bytes" });
    } finally {
      codeMode.close();
    }
  }
});

// Snippets that the compiler rejects as typed code: a display of values that no one type holds,
// and a JSON document's values in a set
const mixed = 'doc = {"name": "x", "tags": ["a", "b"], "size": 3}\nfor k in doc:\n    print(k, doc[k])\n';
const loaded = 'import json\nissues = json.loads(\'[{"n": 2}, {"n": 1}, {"n": 2}]\')\nprint(sorted({issue["n"] for issue in issues}))\n';

test("createCodeMode falls back to dynamic Any, with warnings, unless told not to", async () => {
  const warned = (text) => text.split("\n").filter((line) => line.startsWith("pystachy: warning: retrying with ")).length;
  for (const workers of [true, false]) {
    const codeMode = createCodeMode({ workers });
    const strict = createCodeMode({ workers, dynamicAnyFallback: false });
    const named = createCodeMode({ workers, compilerEnv: { PYSTACHY_DYNAMIC_ANY_FALLBACK: "0" } });
    try {
      const fell = await codeMode.execute(mixed);
      assert.deepEqual({ ...fell, warnings: undefined }, { status: 0, stdout: "name x\ntags ['a', 'b']\nsize 3\n", stderr: "", warnings: undefined });
      assert.equal(warned(fell.warnings), 1);
      assert.match(fell.warnings, /^pystachy: warning: retrying with <codemode>\.py compiled with dynamic Any, as if it began with '# pystachy: dynamic-any' \(<codemode>\.py:1: /);
      // the second level: the module's json.loads() results as Any values
      const json = await codeMode.execute(loaded);
      assert.deepEqual({ ...json, warnings: undefined }, { status: 0, stdout: "[1, 2]\n", stderr: "", warnings: undefined });
      assert.equal(warned(json.warnings), 2);
      assert.match(json.warnings, /retrying with the json\.loads\(\) results of <codemode>\.py held as Any values, as if each were annotated Any/);
      const both = await codeMode.compileWithWarnings(mixed);
      assert.ok(both.module instanceof WebAssembly.Module);
      assert.equal(both.warnings, fell.warnings);
      assert.deepEqual(await codeMode.compileWithWarnings('print("ok")\n').then((got) => got.warnings), "");
      // warnings are whole lines, each a warning; a compile that fails after its retries has
      // the error alone in stderr and the retries in warnings, however the snippet is compiled
      for (const text of [fell.warnings, json.warnings]) assert.equal(warned(text), text.split("\n").length - 1);
      const failed = await codeMode.execute(mixed + "print(unknown_name)\n");
      assert.deepEqual({ ...failed, warnings: undefined },
        { status: 1, stdout: "", stderr: "<codemode>.py:4: error: name 'unknown_name' is not defined\n", warnings: undefined });
      assert.equal(warned(failed.warnings), 1);
      assert.equal(failed.warnings.split("\n").length, 2);
      for (const compile of [codeMode.compile, codeMode.compileWithWarnings, (source) => codeMode.codeMode(source)]) {
        await assert.rejects(compile(mixed + "print(unknown_name)\n"),
          { code: 1, message: "<codemode>.py:4: error: name 'unknown_name' is not defined", warnings: failed.warnings });
      }
      await assert.rejects(codeMode.compileWithWarnings("print(unknown_name)\n"), (error) => {
        assert.equal(error.message, "<codemode>.py:1: error: name 'unknown_name' is not defined");
        assert.equal(warned(error.warnings), 1);  // (the retry that the fallback made first)
        return true;
      });
      // without the fallback, the first error
      for (const mode of [strict, named]) {
        const refused = await mode.execute(mixed);
        assert.equal(refused.status, 1);
        assert.equal(refused.warnings, undefined);
        assert.match(refused.stderr, /^<codemode>\.py:1: error: expected str, got list\[str\]/);
        assert.deepEqual(await mode.execute("print(unknown_name)\n"),
          { status: 1, stdout: "", stderr: "<codemode>.py:1: error: name 'unknown_name' is not defined\n" });
        assert.equal((await mode.execute(loaded)).status, 1);
        await assert.rejects(mode.compileWithWarnings("print(unknown_name)\n"),
          { code: 1, message: "<codemode>.py:1: error: name 'unknown_name' is not defined", warnings: "" });
      }
      // a PYSTACHY_DYNAMIC_ANY_FALLBACK in compilerEnv decides before the option, either way
      for (const [options, falls] of [
        [{ dynamicAnyFallback: false, compilerEnv: { PYSTACHY_DYNAMIC_ANY_FALLBACK: "1" } }, true],
        [{ dynamicAnyFallback: true, compilerEnv: { PYSTACHY_DYNAMIC_ANY_FALLBACK: "0" } }, false],
        [{ dynamicAnyFallback: true, compilerEnv: { PYSTACHY_DYNAMIC_ANY_FALLBACK: "" } }, false],
      ]) {
        const mode = createCodeMode({ workers, ...options });
        try {
          const got = await mode.execute(mixed);
          assert.equal(got.status, falls ? 0 : 1, JSON.stringify(options));
          assert.equal(got.warnings, falls ? fell.warnings : undefined);
        } finally {
          mode.close();
        }
      }
      // PYSTACHY_TIMING=1's records are no warnings, and no part of an error
      const timed = createCodeMode({ workers, compilerEnv: { PYSTACHY_TIMING: "1" } });
      try {
        assert.deepEqual(await timed.execute('print("ok")\n'), { status: 0, stdout: "ok\n", stderr: "" });
        assert.equal((await timed.execute(mixed)).warnings, fell.warnings);
        assert.deepEqual(await timed.execute(mixed + "print(unknown_name)\n"), failed);
      } finally {
        timed.close();
      }
    } finally {
      codeMode.close();
      strict.close();
      named.close();
    }
  }
  assert.throws(() => createCodeMode({ dynamicAnyFallback: "yes" }), TypeError);
});

// A hand-written Wasm module's unsigned LEB128 integers and its sections
const uleb = (n) => { const out = []; do { let b = n & 0x7f; n >>>= 7; if (n) b |= 0x80; out.push(b); } while (n); return out; };
const section = (id, body) => [id, ...uleb(body.length), ...body];

// A WASI command that writes each [fd, bytes] and returns, with the export that lets a host cap
// its memory: one data segment holds its iovecs and then what they point to. Where bytes is a
// number, it writes that many zero bytes, which the memory after the segment holds. Given
// otherwise, it makes those writes instead when its stdin is empty.
function wasiWriter(writes, otherwise) {
  const name = (text) => [...uleb(text.length), ...new TextEncoder().encode(text)];
  const wasi = (text) => [...name("wasi_snapshot_preview1"), ...name(text), 0, 0];
  const choose = otherwise !== undefined;
  const all = choose ? [...writes, ...otherwise] : writes;
  const base = 8, table = 8 * (all.length + (choose ? 1 : 0));
  const data = new Uint8Array(table + all.reduce((n, [, bytes]) => n + (typeof bytes === "number" ? 0 : bytes.length), 0));
  const zeros = Math.max(0, ...all.map(([, bytes]) => (typeof bytes === "number" ? bytes : 0)));
  const view = new DataView(data.buffer);
  if (choose) {
    // (the iovec after the writes': one byte of stdin, read to address 4)
    view.setUint32(8 * all.length, 4, true);
    view.setUint32(8 * all.length + 4, 1, true);
  }
  let at = table;
  // (fd_write(fd, iovec, 1, nwritten at 0) for each, dropped)
  const calls = all.map(([fd, bytes], k) => {
    if (typeof bytes === "number") {
      view.setUint32(8 * k, base + data.length, true);
      view.setUint32(8 * k + 4, bytes, true);
    } else {
      view.setUint32(8 * k, base + at, true);
      view.setUint32(8 * k + 4, bytes.length, true);
      data.set(bytes, at);
      at += bytes.length;
    }
    return [0x41, fd, 0x41, base + 8 * k, 0x41, 1, 0x41, 0, 0x10, 0, 0x1a];
  });
  // (no locals; with otherwise, fd_read(0, iovec, 1, nread at 0), dropped, and a branch on nread)
  const start = choose ? [
    0, 0x41, 0, 0x41, base + 8 * all.length, 0x41, 1, 0x41, 0, 0x10, 1, 0x1a, 0x41, 0, 0x28, 2, 0,
    0x04, 0x40, ...calls.slice(0, writes.length).flat(), 0x05, ...calls.slice(writes.length).flat(), 0x0b, 0x0b,
  ] : [0, ...calls.flat(), 0x0b];
  const imports = choose ? 2 : 1;
  assert.ok(all.every(([fd]) => fd < 64) && base + table < 64);  // (one-byte constants)
  return new Uint8Array([
    0, 0x61, 0x73, 0x6d, 1, 0, 0, 0,
    ...section(1, [3, 0x60, 4, 0x7f, 0x7f, 0x7f, 0x7f, 1, 0x7f, 0x60, 0, 0, 0x60, 1, 0x7f, 0]),
    ...section(2, [imports, ...wasi("fd_write"), ...(imports === 2 ? wasi("fd_read") : [])]),
    ...section(3, [2, 1, 2]),
    ...section(5, [1, 0, ...uleb(Math.ceil((base + data.length + zeros) / 65536) + 1)]),
    ...section(7, [3, ...name("memory"), 2, 0, ...name("_start"), 0, imports, ...name("pys_wasi_memory_cap"), 0, imports + 1]),
    ...section(10, [2, ...uleb(start.length), ...start, 2, 0, 0x0b]),
    ...section(11, [1, 0, 0x41, base, 0x0b, ...uleb(data.length), ...data]),
  ]);
}

// The compiler verifies the typed IR it builds, and what the check finds is a warning on stderr
// of a compilation that succeeds (PYSTACHY_IRCHECK). A stand-in compiler writes such a warning
// and a program: the hosts return it as they return any other warning, where the caller sees it
test("execute returns what the compiler's internal check warned of", async () => {
  const text = (string) => new TextEncoder().encode(string);
  const finding = "pystachy: warning: internal check failed in @main.init (block L2: rt dict.set operand 2 needs *int, got *str); "
    + "the compiled program may misbehave. Please report it at https://github.com/den-run-ai/pystachy/issues. "
    + "PYSTACHY_IRCHECK=1 makes this an error, PYSTACHY_IRCHECK=0 turns the check off.\n";
  const program = wasiWriter([[1, text("ok\n")]]);
  const compiler = wasiWriter([[1, program], [2, text(finding)]]);
  assert.ok(WebAssembly.validate(program) && WebAssembly.validate(compiler));
  for (const workers of [true, false]) {
    const codeMode = createCodeMode({ workers, compiler });
    try {
      assert.deepEqual(await codeMode.execute('print("ok")\n'), { status: 0, stdout: "ok\n", stderr: "", warnings: finding });
      const both = await codeMode.compileWithWarnings('print("ok")\n');
      assert.ok(both.module instanceof WebAssembly.Module);
      assert.equal(both.warnings, finding);
    } finally {
      codeMode.close();
    }
  }
  // (the package's compiler checks by default, and a snippet that it finds nothing in has no
  // warnings, with the check or without it)
  for (const compilerEnv of [{}, { PYSTACHY_IRCHECK: "0" }]) {
    const codeMode = createCodeMode({ compilerEnv });
    try {
      assert.deepEqual(await codeMode.execute('print(sum(range(4)))\n'), { status: 0, stdout: "6\n", stderr: "" });
    } finally {
      codeMode.close();
    }
  }
});

// The JavaScript API lets no engine compile a function of more than 7,654,321 bytes, and the code
// of a long list or dict display can be longer (a list of 600 one-item lists, at
// v0.14.0-alpha.3). A stand-in compiler writes a warning and such a program, whatever the emitter
// writes for a display: one function, a byte too long, whose body is its count of locals (none),
// unreachable instructions (zero bytes) and its end. For an empty source it writes a program
// that prints ok.
const okProgram = wasiWriter([[1, new TextEncoder().encode("ok\n")]]);
const retried = "pystachy: warning: retrying with <codemode>.py compiled with dynamic Any, as if it began with '# pystachy: dynamic-any'"
  + " (<codemode>.py:1: expected int, got str)\n";
const tooLong = 7654321 + 1;
const tooLargeCompiler = wasiWriter([
  [2, new TextEncoder().encode(retried)],
  [1, Uint8Array.from([0, 0x61, 0x73, 0x6d, 1, 0, 0, 0, ...section(1, [1, 0x60, 0, 0]), ...section(3, [1, 0]),
    10, ...uleb(1 + uleb(tooLong).length + tooLong), 1, ...uleb(tooLong)])],
  [1, tooLong - 1], [1, Uint8Array.of(0x0b)],
], [[1, okProgram]]);
const tooLarge = "pystachy: error: the compiled program is too large for the WebAssembly engine. A very long list or dict literal is the usual cause: "
  + "load the data with json.loads() from a string, or pass it in through a tool or the files map (the engine's message: ";
// whether error is said and then the engine's message, which ends its one line in parentheses
const says = (error, said) => error.startsWith(said) && /^[^\n]+\)\n$/.test(error.slice(said.length));

// The engine's refusal of what the compiler wrote is a compile error, not a rejection with the
// engine's error: execute resolves with status 1 and the reason in stderr, and the next call works
test("a compiled program that the engine refuses is a compile error, and the host carries on", async () => {
  // (a module that does not validate: its function drops a value from an empty stack)
  const invalid = Uint8Array.from([0, 0x61, 0x73, 0x6d, 1, 0, 0, 0,
    ...section(1, [1, 0x60, 0, 0]), ...section(3, [1, 0]), ...section(10, [1, 3, 0, 0x1a, 0x0b])]);
  assert.ok(WebAssembly.validate(okProgram) && WebAssembly.validate(tooLargeCompiler) && !WebAssembly.validate(invalid));
  for (const workers of [true, false]) {
    const codeMode = createCodeMode({ workers, compiler: tooLargeCompiler });
    const unaccepted = createCodeMode({ workers, compiler: wasiWriter([[1, invalid]]) });
    try {
      for (let round = 0; round < 2; round++) {
        const refused = await codeMode.execute("xs = [[0], [1]]\n");
        assert.deepEqual({ ...refused, stderr: "" }, { status: 1, stdout: "", stderr: "", warnings: retried });
        assert.ok(says(refused.stderr, tooLarge), refused.stderr);
        assert.deepEqual(await codeMode.execute(""), { status: 0, stdout: "ok\n", stderr: "" });
        for (const compile of [codeMode.compile, codeMode.compileWithWarnings, (source) => codeMode.codeMode(source)]) {
          await assert.rejects(compile("xs = [[0], [1]]\n"), { code: 1, message: refused.stderr.trimEnd(), warnings: retried });
        }
      }
      // (what else an engine refuses is reported as it is: nothing says that it is too large)
      const other = await unaccepted.execute('print("ok")\n');
      assert.deepEqual({ ...other, stderr: "" }, { status: 1, stdout: "", stderr: "" });
      assert.ok(says(other.stderr, "pystachy: error: the WebAssembly engine did not accept the compiled program. "
        + "Please report it at https://github.com/den-run-ai/pystachy/issues (the engine's message: "), other.stderr);
    } finally {
      codeMode.close();
      unaccepted.close();
    }
  }
});

// The acceptance benchmark (tests/codemode/README.md): programs as agents write them, unchanged
test("code mode runs the acceptance snippets as CPython does, but those listed as rejected", async () => {
  const codeMode = createCodeMode();
  try {
    const rows = await runSnippets(codeMode);
    assert.ok(rows.length >= 30);
    // (a snippet that runs and prints something else is a wrong result, listed or not)
    assert.deepEqual(rows.filter((row) => row.verdict === "differs").map((row) => row.name), []);
    assert.deepEqual(rows.filter((row) => row.verdict !== "match").map((row) => row.name), expectedRejections());
    // (the compiler's check of the IR it built warns in no snippet: a finding is a compiler bug,
    // whatever the snippet printed)
    assert.deepEqual(rows.filter((row) => row.findings > 0).map((row) => row.name), []);
  } finally {
    codeMode.close();
  }
});

test("warm does the first call's work ahead of time, and reports its failures", async () => {
  for (const workers of [true, false]) {
    const codeMode = createCodeMode({ workers });
    try {
      assert.equal(await codeMode.warm(), undefined);
      assert.deepEqual(await codeMode.execute(issues, { tools: new Map([["issues", () => "closed\nopen\nopen"]]) }),
        { status: 0, stdout: "open 2\n", stderr: "" });
      await assert.rejects(codeMode.warm(0), { code: "ERR_OUT_OF_RANGE" });
    } finally {
      codeMode.close();
    }
  }
  // (a library without codemode.py, so the warmup does not compile)
  const broken = createCodeMode({ library: new Map() });
  try {
    await assert.rejects(broken.warm(), { code: 1, message: /module 'codemode' is not supported/ });
  } finally {
    broken.close();
  }
});

// The compiler that runs out of memory writes what a program that does writes, MemoryError alone:
// the host, which runs the two apart, says which it was
test("a compile past compileMemoryLimit says that the compiler ran out of memory, and the host carries on", async () => {
  const outOfMemory = "pystachy: error: the compiler ran out of memory compiling the snippet: its limit is 67108864 bytes, "
    + "which the host's compileMemoryLimit option raises. A shorter snippet needs less memory, and so does data that json.loads() reads "
    + "from a string in place of a long list or dict literal (the compiler's message: MemoryError)";
  // (logging's compile keeps more than 64 MiB live)
  const logging = 'import logging\nlogging.getLogger("x").warning("w")\n';
  for (const workers of [true, false]) {
    const codeMode = createCodeMode({ workers, compileMemoryLimit: 64 << 20 });
    try {
      assert.deepEqual(await codeMode.execute(logging), { status: 1, stdout: "", stderr: `${outOfMemory}\n` });
      for (const compile of [codeMode.compile, codeMode.compileWithWarnings, (source) => codeMode.codeMode(source)]) {
        await assert.rejects(compile(logging), { code: 1, message: outOfMemory, warnings: "" });
      }
      assert.deepEqual(await codeMode.execute('print("ok")\n'), { status: 0, stdout: "ok\n", stderr: "" });
      // a program that outgrows its own limit still ends with MemoryError and nothing else
      assert.deepEqual(await codeMode.execute("xs = [i for i in range(20_000_000)]\n", { memoryLimit: 64 << 20 }),
        { status: 1, stdout: "", stderr: "MemoryError\n" });
    } finally {
      codeMode.close();
    }
  }
  for (const compileMemoryLimit of [0, 1.5, 2 ** 33]) {
    assert.throws(() => createCodeMode({ compileMemoryLimit }), { code: "ERR_OUT_OF_RANGE" });
  }
});

// A limit out of its range is the caller's mistake about one option: a RangeError that names it,
// on this thread and from worker threads, whose errors reach the caller rebuilt. The compiler's
// limit is compileMemoryLimit, also where it is below the memory the compiler starts with; the
// program's stays memoryLimit.
test("a memory limit out of its range is a RangeError that names its option", async () => {
  const rangeError = (message) => (error) => {
    assert.equal(Object.getPrototypeOf(error), RangeError.prototype);
    assert.equal(error.code, "ERR_OUT_OF_RANGE");
    if (typeof message === "string") assert.equal(error.message, message);
    else assert.match(error.message, message);
    return true;
  };
  const ok = 'print("ok")\n';
  const sizes = [];
  for (const workers of [true, false]) {
    for (const compileMemoryLimit of [-1, 0, 1.5, 2 ** 33, "64M"]) {
      assert.throws(() => createCodeMode({ workers, compileMemoryLimit }),
        rangeError("compileMemoryLimit must be a positive integer number of bytes, at most 2 ** 32"));
    }
    // (8 MiB: the compiler's stack alone takes as much of its memory)
    const small = createCodeMode({ workers, compileMemoryLimit: 8 << 20 });
    try {
      const below = /^compileMemoryLimit is below the compiler's initial memory of (\d+) bytes$/;
      for (const call of [small.execute, small.compile, small.compileWithWarnings, small.codeMode]) {
        await assert.rejects(call(ok), rangeError(below));
      }
      await assert.rejects(small.warm(), rangeError(below));
      sizes.push(Number(below.exec(await small.execute(ok).catch((error) => error.message))[1]));
    } finally {
      small.close();
    }
    const codeMode = createCodeMode({ workers });
    try {
      for (const memoryLimit of [-1, 0, 1.5, 2 ** 33, "64M"]) {
        await assert.rejects(codeMode.execute(ok, { memoryLimit }),
          rangeError("memoryLimit must be a positive integer number of bytes, at most 2 ** 32"));
      }
      await assert.rejects(codeMode.execute(ok, { memoryLimit: 1 << 20 }),
        rangeError(/^memoryLimit is below the guest's initial memory of \d+ bytes$/));
      assert.deepEqual(await codeMode.execute(ok), { status: 0, stdout: "ok\n", stderr: "" });
    } finally {
      codeMode.close();
    }
  }
  // the size named is the compiler's memory as it starts: whole pages, more than the limit given
  assert.equal(sizes[0], sizes[1]);
  assert.ok(sizes[0] > 8 << 20 && sizes[0] % 65536 === 0, `${sizes[0]}`);
});

// The package as npm delivers it (checkPackage, which the Release workflow also runs before it
// publishes): packed, installed offline into a project of its own, and run there by name.
test("npm installs the packed package, and its README example runs by name", (t) => {
  if (spawnSync("npm", ["--version"]).status !== 0) {
    t.skip("npm is not installed");
    return;
  }
  const work = mkdtempSync(join(tmpdir(), "pystachy-npm-"));
  t.after(() => rmSync(work, { recursive: true, force: true }));
  assert.equal(checkPackage(dir, join(work, "ok")), join(work, "ok", `${manifest.name}-${manifest.version}.tgz`));
  // a file changed after packaging fails the check before npm packs it
  const changed = join(work, "changed");
  cpSync(dir, changed, { recursive: true });
  writeFileSync(join(changed, "README.md"), "changed\n");
  assert.throws(() => checkPackage(changed, join(work, "out")), /README\.md does not match SHA256SUMS/);
});

// The Release workflow's call, with folders relative to the checkout (npm/package, npm/dist)
test("--check packs and checks a package given relative folders", (t) => {
  if (spawnSync("npm", ["--version"]).status !== 0) {
    t.skip("npm is not installed");
    return;
  }
  mkdirSync(join(root, "build"), { recursive: true });
  const work = mkdtempSync(join(root, "build", "pystachy-npm-relative-"));
  t.after(() => rmSync(work, { recursive: true, force: true }));
  cpSync(dir, join(work, "package"), { recursive: true });
  const at = relative(root, work);
  const result = spawnSync(process.execPath, ["wasm/package.mjs", "--check", join(at, "package"), `v${manifest.version}`, join(at, "dist")],
    { cwd: root, encoding: "utf8" });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout, `version=${manifest.version}\ndist_tag=${distTag(manifest.version)}\ntarball=${join(work, "dist", `${manifest.name}-${manifest.version}.tgz`)}\n`);
});

// The Release workflow publishes the tarball by a path that npm reads as a file: npm reads a bare
// relative one (dist/NAME.tgz) as a GitHub repository, which failed v0.8.0-alpha.2's first publish
test("release.yml names the tarball it publishes as npm reads a file", (t) => {
  const [, spec] = /\bnpm publish (\S+)/.exec(readFileSync(join(root, ".github/workflows/release.yml"), "utf8"));
  assert.match(spec, /^(\.\/|\/|"\$)/);
  const npmRoot = spawnSync("npm", ["root", "-g"], { encoding: "utf8" });
  if (npmRoot.status !== 0) {
    t.skip("npm is not installed");
    return;
  }
  // (npm's own parser of package specs, as npm publish reads its argument)
  const npa = createRequire(import.meta.url)(join(npmRoot.stdout.trim(), "npm/node_modules/npm-package-arg"));
  assert.equal(npa(spec.replaceAll("*", `${manifest.name}-${manifest.version}`)).type, "file");
  assert.equal(npa(`dist/${manifest.name}-${manifest.version}.tgz`).type, "git");
});

test("a prerelease publishes under its own dist-tag", () => {
  assert.deepEqual(["0.8.0-alpha.2", "1.0.0-rc.1", "1.0.0"].map(distTag), ["alpha", "rc", "latest"]);
});

test("createCodeMode chooses worker threads where Node has them", () => {
  assert.equal(workersAvailable(), true);
  const codeMode = createCodeMode();
  assert.equal(codeMode.threaded, true);
  codeMode.close();
  assert.throws(() => createCodeMode({ workers: "yes" }), TypeError);
});

// A Chromium page that serves the package, cross-origin isolated if asked; undefined (the test
// skipped) where Playwright is not installed.
async function chromiumPage(t, isolated) {
  const load = createRequire(import.meta.url);
  let chromium, channel;
  try {
    ({ chromium } = load("playwright"));
  } catch {
    try {
      ({ chromium } = load("playwright-core"));
      channel = "chrome";
    } catch {
      t.skip("Playwright is not installed");
      return undefined;
    }
  }
  const types = { ".mjs": "text/javascript", ".wasm": "application/wasm" };
  const isolation = isolated ? { "cross-origin-opener-policy": "same-origin", "cross-origin-embedder-policy": "require-corp" } : {};
  const server = createServer((request, response) => {
    const path = new URL(request.url, "http://localhost").pathname;
    if (path === "/") return response.writeHead(200, { "content-type": "text/html", ...isolation }).end("<!doctype html><title>code mode</title>");
    const name = path.slice(1);
    if (!manifest.files.includes(name)) return response.writeHead(404).end();
    response.writeHead(200, { "content-type": types[extname(name)] ?? "application/octet-stream", ...isolation })
      .end(readFileSync(join(dir, name)));
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const browser = await chromium.launch(channel === undefined ? {} : { channel });
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  return page;
}

for (const isolated of [false, true]) {
  test(`the package runs in Chromium on ${isolated ? "a cross-origin isolated" : "an ordinary"} page`, async (t) => {
    const page = await chromiumPage(t, isolated);
    if (page === undefined) return;
    const { refused, ...result } = await page.evaluate(async ({ issues, compiler }) => {
      const { createCodeMode } = await import("/index.mjs");
      const codeMode = createCodeMode();
      const threaded = codeMode.threaded;
      await codeMode.warm();
      const answer = () => "closed\nopen\nopen";
      const tools = new Map([["issues", threaded ? async () => answer() : answer]]);
      const ran = await codeMode.execute(issues, { tools });
      const failed = await codeMode.execute("print(unknown_name)\n");
      // (a traceback names the program's frames, whose modules the page compiled as they downloaded)
      const raised = await codeMode.execute('def f():\n    raise KeyError("k")\nf()\n');
      codeMode.close();
      // (the stand-in compiler's program, which the browser's engine refuses, and its next one)
      const standIn = createCodeMode({ compiler: new Uint8Array(compiler) });
      const refused = await standIn.execute("xs = [[0], [1]]\n");
      const next = await standIn.execute("");
      standIn.close();
      return { threaded, ran, failed: failed.status, raised, refused, next };
    }, { issues, compiler: [...tooLargeCompiler] });
    assert.deepEqual(result, {
      threaded: isolated, ran: { status: 0, stdout: "open 2\n", stderr: "" }, failed: 1,
      raised: {
        status: 1, stdout: "",
        stderr: "Traceback (most recent call last):\n  File \"<codemode>.py\", line 3, in <module>\n  File \"<codemode>.py\", line 2, in f\nKeyError: 'k'\n",
      },
      next: { status: 0, stdout: "ok\n", stderr: "" },
    });
    assert.deepEqual({ ...refused, stderr: "" }, { status: 1, stdout: "", stderr: "", warnings: retried });
    assert.ok(says(refused.stderr, tooLarge), refused.stderr);
  });
}
