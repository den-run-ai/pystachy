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
      // a compile error resolves, with the compiler's diagnostics
      assert.deepEqual(await codeMode.execute("print(unknown_name)\n"),
        { status: 1, stdout: "", stderr: "<codemode>.py:1: error: name 'unknown_name' is not defined\n" });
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

test("a compile past compileMemoryLimit fails with MemoryError, and the host carries on", async () => {
  for (const workers of [true, false]) {
    const codeMode = createCodeMode({ workers, compileMemoryLimit: 64 << 20 });
    try {
      // (logging's compile keeps more than 64 MiB live)
      const failed = await codeMode.execute('import logging\nlogging.getLogger("x").warning("w")\n');
      assert.equal(failed.status, 1);
      assert.match(failed.stderr, /MemoryError/);
      assert.deepEqual(await codeMode.execute('print("ok")\n'), { status: 0, stdout: "ok\n", stderr: "" });
    } finally {
      codeMode.close();
    }
  }
  for (const compileMemoryLimit of [0, 1.5, 2 ** 33]) {
    assert.throws(() => createCodeMode({ compileMemoryLimit }), { code: "ERR_OUT_OF_RANGE" });
  }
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

// The Release workflow publishes or stages the tarball by a path that npm reads as a file: npm reads
// a bare relative one (dist/NAME.tgz) as a GitHub repository, which failed v0.8.0-alpha.2's first publish
test("release.yml names the tarball it publishes as npm reads a file", (t) => {
  const workflow = readFileSync(join(root, ".github/workflows/release.yml"), "utf8");
  const specs = [...workflow.matchAll(/\bnpm (?:stage )?publish (\S+)/g)].map(([, spec]) => spec);
  assert.equal(specs.length, 2);
  for (const spec of specs) assert.match(spec, /^(\.\/|\/|"\$)/);
  // (and the npm it installs publishes under a dist-tag by trusted publishing: 11.21.0 or later)
  const [, major, minor] = /npm install --global [^\n]*npm@(\d+)\.(\d+)\.\d+/.exec(workflow).map(Number);
  assert.ok(major > 11 || (major === 11 && minor >= 21), `npm ${major}.${minor}`);
  const npmRoot = spawnSync("npm", ["root", "-g"], { encoding: "utf8" });
  if (npmRoot.status !== 0) {
    t.skip("npm is not installed");
    return;
  }
  // (npm's own parser of package specs, as npm publish reads its argument)
  const npa = createRequire(import.meta.url)(join(npmRoot.stdout.trim(), "npm/node_modules/npm-package-arg"));
  for (const spec of specs) assert.equal(npa(spec.replaceAll("*", `${manifest.name}-${manifest.version}`)).type, "file");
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
    const result = await page.evaluate(async (issues) => {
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
      return { threaded, ran, failed: failed.status, raised };
    }, issues);
    assert.deepEqual(result, {
      threaded: isolated, ran: { status: 0, stdout: "open 2\n", stderr: "" }, failed: 1,
      raised: {
        status: 1, stdout: "",
        stderr: "Traceback (most recent call last):\n  File \"<codemode>.py\", line 3, in <module>\n  File \"<codemode>.py\", line 2, in f\nKeyError: 'k'\n",
      },
    });
  });
}
