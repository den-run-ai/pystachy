// Pystachy code mode: compile Python snippets to WebAssembly and run them with host tools, from
// this package's files alone, in Node 22 or later or a browser. No native compiler, LLVM or
// repository checkout is needed (wasm/README.md, "Deploying code mode").
import { checkFiles, createWebCodeMode } from "./web.mjs";
import { createWorkerCodeMode } from "./web_worker.mjs";

export { createWebCodeMode, createWorkerCodeMode };

const file = (name) => new URL(name, import.meta.url);

// The package's runtime, compiler and library, which either host loads: fetched, or in Node read
// from their files.
export const artifacts = Object.freeze({
  runtime: file("runtime.wasm"), compiler: file("compiler.wasm"), library: file("lib.bundle"),
});

const NODE = typeof process !== "undefined" && typeof process.versions?.node === "string";

// whether guests can run on worker threads: shared memory (in a browser, a cross-origin isolated
// page) and Web Workers or Node's worker threads
export function workersAvailable() {
  if (typeof SharedArrayBuffer !== "function" || globalThis.crossOriginIsolated === false) return false;
  return NODE || typeof Worker === "function";
}

// A code mode host. workers: "auto" (worker threads where workersAvailable(), else this thread),
// true or false. On worker threads tools may answer with promises, a run can have a deadline
// (executionTimeoutMs) and a page keeps running; on this thread tools must answer synchronously.
// runtime, compiler and library replace the package's artifacts; compilerEnv sets the compiler's
// variables (WASM_LINES=0: no line table, so a traceback shows only the line that raised);
// compileMemoryLimit caps each compile's memory in bytes (default 256 MiB: past it the compile
// fails with an error that says the compiler ran out of memory, where a program's is MemoryError).
// dynamicAnyFallback (default true): a snippet that the compiler rejects is compiled again with
// dynamic Any, then with its json.loads() results as Any values, each with a warning
// (PYSTACHY_DYNAMIC_ANY_FALLBACK=1, docs/dynamic-any.md); a snippet that compiles without it
// compiles to the same module. false reports the first error. A PYSTACHY_DYNAMIC_ANY_FALLBACK
// in compilerEnv takes precedence over the option, whichever way each says ("1": fall back;
// any other value: do not).
//
// execute(source, options) compiles and runs source and resolves to { status, stdout, stderr },
// the program's output as text, and where the compiler warned as it compiled, warnings: its
// warnings, each a line with its newline (web.mjs). A compile error resolves too, with a nonzero
// status (3: a construct the direct emitter does not support yet), the error as stderr and the
// warnings before it, a fallback's retries, as warnings. So does a compiled program that the
// engine refuses, as too large for it where a function's code is past the engine's limit, with
// status 1 and an error that says so. Options are run's:
// args, env, stdin, tools (a Map of names to functions from a string to a string), files (a Map
// of absolute paths to Uint8Arrays, each a file's bytes: another value, such as a string, rejects
// with a TypeError that names its path), memoryLimit and, on worker threads, executionTimeoutMs,
// whose expiry rejects with ERR_SCRIPT_EXECUTION_TIMEOUT. compile, compileWithWarnings, run and
// codeMode are the hosts' own (web.mjs): compile resolves to the module alone and codeMode to the
// exit status alone, so neither reports a compilation's warnings; a compilation that fails
// rejects there with an Error that has them (warnings) beside its code.
// warm(count) does the first call's work ahead of time (loading, a worker's start and V8's
// first compile of the compiler's and runtime's functions) by compiling and running a small
// program on count workers (default 1; one thread without them). close() ends idle workers.
export function createCodeMode({
  workers = "auto", runtime = artifacts.runtime, compiler = artifacts.compiler, library = artifacts.library, compilerEnv = {},
  compileMemoryLimit, dynamicAnyFallback = true,
} = {}) {
  if (workers !== "auto" && typeof workers !== "boolean") throw new TypeError('workers must be "auto", true or false');
  if (typeof dynamicAnyFallback !== "boolean") throw new TypeError("dynamicAnyFallback must be true or false");
  const threaded = workers === "auto" ? workersAvailable() : workers;
  const env = dynamicAnyFallback ? { PYSTACHY_DYNAMIC_ANY_FALLBACK: "1", ...compilerEnv } : compilerEnv;
  const host = threaded
    ? createWorkerCodeMode({ runtime, compiler, library, compilerEnv: env, compileMemoryLimit, script: file("web_worker.mjs") })
    : createWebCodeMode({ runtime, compiler, library, compilerEnv: env, compileMemoryLimit });

  function run(module, options = {}) {
    if (!threaded && options.executionTimeoutMs !== undefined) {
      throw new TypeError("executionTimeoutMs needs worker threads (createCodeMode({ workers: true }))");
    }
    return host.run(module, options);
  }

  async function execute(source, { stdout, stderr, ...options } = {}) {
    if (stdout !== undefined || stderr !== undefined) throw new TypeError("execute returns stdout and stderr: use run for callbacks");
    // (run checks files too: here before the compile, since they are the caller's, whatever the snippet)
    if (options.files !== undefined) checkFiles(options.files);
    let module, warnings;
    try {
      ({ module, warnings } = await host.compileWithWarnings(source));
    } catch (error) {
      if (!Number.isInteger(error?.code)) throw error;
      const failed = { status: error.code, stdout: "", stderr: `${error.message}\n` };
      if (typeof error.warnings === "string" && error.warnings !== "") failed.warnings = error.warnings;
      return failed;
    }
    const out = new TextDecoder(), err = new TextDecoder();
    let outText = "", errText = "";
    const status = await run(module, {
      ...options,
      stdout: (bytes) => { outText += out.decode(bytes, { stream: true }); },
      stderr: (bytes) => { errText += err.decode(bytes, { stream: true }); },
    });
    const result = { status, stdout: outText + out.decode(), stderr: errText + err.decode() };
    if (warnings !== "") result.warnings = warnings;
    return result;
  }

  async function warm(count = 1) {
    if (threaded) return host.warm(count);
    if (!(Number.isSafeInteger(count) && count > 0)) {
      throw Object.assign(new RangeError("count must be a positive integer"), { code: "ERR_OUT_OF_RANGE" });
    }
    return host.warm(); // (one thread, warmed once)
  }

  return {
    threaded,
    compile: host.compile,
    compileWithWarnings: host.compileWithWarnings,
    run,
    execute,
    codeMode: async (source, options) => run(await host.compile(source), options),
    warm,
    close: () => host.close?.(),
  };
}
