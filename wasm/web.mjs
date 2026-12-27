// Code mode without Node: compile Python source with the source compiler built as Wasm (wasm/build.sh
// compiler-wasm) and run the result on the runtime reactor, in this thread, with host tools. A browser
// page or Web Worker, Deno or Node can import it; it needs WebAssembly, fetch for URLs, and crypto.
// Programs that the direct emitter refuses need the LLVM fallback, which has no Wasm build: compile
// rejects them with code 3.
import { checkMemoryLimit, compilerDiagnostics, runProgramAsync } from "./link.mjs";
import { checkTools } from "./tools.mjs";
import { MemoryWasi } from "./wasi.mjs";

const HOME = "/pystachy";
const MAGIC = "PYSTACHY-LIB 1\n";
const encoder = new TextEncoder();
const decoder = new TextDecoder();

const NODE = typeof process !== "undefined" && typeof process.versions?.node === "string";

// The response at a URL, or in Node, whose fetch reads no file, the bytes of a file: URL or path.
async function fetched(source) {
  let url;
  try {
    url = new URL(source, globalThis.location?.href);
  } catch {
    if (!NODE) throw new TypeError(`not a URL: ${source}`);
  }
  if (NODE && (url === undefined || url.protocol === "file:")) {
    const { readFile } = await import("node:fs/promises");
    return readFile(url ?? source);
  }
  const response = await fetch(url);
  if (!response.ok) throw new Error(`cannot fetch ${source}: ${response.status}`);
  return response;
}

// A compiled module, given compiled, as its bytes or as its URL (read as fetched() reads it)
export async function load(source) {
  if (source instanceof WebAssembly.Module) return source;
  if (typeof source === "string" || source instanceof URL) {
    const got = await fetched(source);
    if (!(got instanceof Response)) return WebAssembly.compile(got);
    // (a server's application/wasm response compiles as it downloads, and browsers cache the code)
    if (typeof WebAssembly.compileStreaming === "function" && got.headers.get("content-type")?.startsWith("application/wasm")) {
      return WebAssembly.compileStreaming(got);
    }
    return WebAssembly.compile(await got.arrayBuffer());
  }
  return WebAssembly.compile(source);
}

function joined(chunks) {
  const out = new Uint8Array(chunks.reduce((n, c) => n + c.length, 0));
  let at = 0;
  for (const chunk of chunks) {
    out.set(chunk, at);
    at += chunk.length;
  }
  return out;
}

// A bundle of lib/'s files (wasm/bundle.mjs): the magic line, then for each file its UTF-8 path
// relative to lib/, a newline, its byte length in decimal, a newline and its bytes.
export function unbundle(bytes) {
  const data = new Uint8Array(bytes);
  if (decoder.decode(data.subarray(0, MAGIC.length)) !== MAGIC) throw new Error("not a Pystachy library bundle");
  const files = new Map();
  let at = MAGIC.length;
  const line = () => {
    const end = data.indexOf(10, at);
    if (end < 0) throw new Error("truncated Pystachy library bundle");
    const text = decoder.decode(data.subarray(at, end));
    at = end + 1;
    return text;
  };
  while (at < data.length) {
    const path = line();
    const size = Number(line());
    if (!Number.isSafeInteger(size) || at + size > data.length) throw new Error(`invalid size for ${path} in library bundle`);
    files.set(path, data.slice(at, at + size));
    at += size;
  }
  return files;
}

// The compiled runtime and compiler modules and lib/'s files that createWebCodeMode takes
// (web_worker.mjs loads them once for its workers).
export function loadArtifacts({ runtime, compiler, library }) {
  return Promise.all([
    load(runtime), load(compiler),
    library instanceof Map ? library
      : typeof library === "string" || library instanceof URL
        ? fetched(library).then((got) => (got instanceof Response ? got.arrayBuffer() : got)).then(unbundle)
        : unbundle(library),
  ]);
}

// The JavaScript API's limit on one function's code, in bytes: no engine compiles a longer one.
const MAX_FUNCTION_SIZE = 7654321;

// The length in bytes of the longest function body in a module's bytes: 0 where they hold no
// code section, or are no module.
function longestFunction(bytes) {
  let at = 8, longest = 0;
  const leb = () => {
    for (let value = 0, shift = 0; shift < 35 && at < bytes.length; shift += 7) {
      const byte = bytes[at++];
      value += (byte & 0x7f) * 2 ** shift;
      if ((byte & 0x80) === 0) return value;
    }
    throw new Error("invalid integer in a Wasm module");
  };
  try {
    while (at < bytes.length) {
      const id = bytes[at++], size = leb();
      if (id !== 10) {
        at += size;
        continue;
      }
      for (let count = leb(); count > 0; count--) {
        const length = leb();
        longest = Math.max(longest, length);
        at += length;
      }
      break;
    }
  } catch {
    // (bytes that are no module hold no function: the engine's message is the whole report)
  }
  return longest;
}

// The module that the compiler wrote as bytes, compiled by the engine. An engine that refuses it
// is a compilation that fails: this rejects with an Error whose code is 1, whose warnings are
// the compilation's and whose message, in the compiler's form, says that the program is too
// large, where it holds a function longer than MAX_FUNCTION_SIZE (a long list or dict display
// compiles to one), or else that the engine did not accept it, and ends with the engine's own
// message.
async function compiled(bytes, warnings) {
  try {
    return await WebAssembly.compile(bytes);
  } catch (error) {
    const message = longestFunction(bytes) > MAX_FUNCTION_SIZE
      ? "the compiled program is too large for the WebAssembly engine. A very long list or dict literal is the usual cause: "
        + "load the data with json.loads() from a string, or pass it in through a tool or the files map"
      : "the WebAssembly engine did not accept the compiled program. Please report it at https://github.com/den-run-ai/pystachy/issues";
    throw Object.assign(new Error(`pystachy: error: ${message} (the engine's message: ${error?.message ?? error})`), { code: 1, warnings });
  }
}

// run's files: a Map whose values are each a file's bytes as a Uint8Array, which wasi.mjs reads
// and replaces as such. Another typed array of single bytes reads as the same bytes: one made
// in another realm (an iframe's, node:vm's, or Node's TextEncoder output under a test runner's
// sandbox, which instanceof does not recognize), a Uint8ClampedArray, an Int8Array or a Buffer.
// Any other value, such as a string, is refused when the call is made: it would trap the
// program at its first read, or read each element of a wider typed array as one byte.
export function checkFiles(files) {
  if (!(files instanceof Map)) throw new TypeError("files must be a Map of absolute paths to bytes");
  for (const [path, bytes] of files) {
    if (!ArrayBuffer.isView(bytes) || bytes.BYTES_PER_ELEMENT !== 1) {
      throw new TypeError(`files: the contents of ${String(path)} must be a Uint8Array (for text, new TextEncoder().encode(text))`);
    }
  }
}

// runtime and compiler: runtime.wasm and wasm_from_source.wasm, as URLs, bytes or compiled
// modules; library: lib/'s files, a Map of relative paths to bytes, a bundle's bytes or its URL.
// compile(source) resolves to a WebAssembly.Module, and compileWithWarnings(source) to
// { module, warnings }, where warnings is the compiler's warnings as it compiled, each a line
// with its newline ("" when none). A compilation that fails rejects with an Error whose message
// is the compiler's error, whose code is its exit status and whose warnings are those before the
// error, in the same form (link.mjs's compilerDiagnostics); so does one whose module the engine
// refuses, with code 1 (compiled, above). run(module, options) resolves to the
// exit status,
// where options are args (with argv[0]), env, stdin (a string or bytes), stdout and stderr
// (functions given each chunk of bytes written), tools (a Map of synchronous functions from a
// string to a string), files (a Map of absolute paths to bytes, each a Uint8Array, which the
// program reads and may change: checkFiles, above) and memoryLimit (a cap on the program's
// memory in bytes). Each call has fresh
// memory, and no files but those. compilerEnv: variables for the compiler (WASM_LINES=0 omits
// the lines section that tracebacks read); compilerStderr: a function given each chunk of bytes
// the compiler writes to stderr, also when it succeeds (its warnings, and the stage timings that
// PYSTACHY_TIMING=1 in compilerEnv asks for, which warnings leave out). warm() compiles and runs
// a small program, so that the next call skips the first call's costs.
// compileMemoryLimit caps the compiler's memory in each compile (default 256 MiB: every compile of
// the test corpus but two nesting stress tests fits): past it the compile fails with code 1
// rather than grow toward the engine's 4 GiB. Its error says that the compiler ran out of memory
// and names this option: what the compiler itself writes then is the runtime's bare MemoryError,
// which a program that outgrows its memoryLimit writes too.
export const COMPILE_MEMORY_LIMIT = 256 * 2 ** 20;
export function createWebCodeMode({
  runtime, compiler, library, compilerEnv = {}, compilerStderr, compileMemoryLimit = COMPILE_MEMORY_LIMIT,
}) {
  checkMemoryLimit(compileMemoryLimit, "compileMemoryLimit");
  if (compilerStderr !== undefined && typeof compilerStderr !== "function") throw new TypeError("compilerStderr must be a function");
  let ready;
  const prepare = () => {
    ready ??= loadArtifacts({ runtime, compiler, library }).catch((error) => {
      ready = undefined;
      throw error;
    });
    return ready;
  };
  const outOfMemory = `pystachy: error: the compiler ran out of memory compiling the snippet: its limit is ${compileMemoryLimit} bytes, `
    + "which the host's compileMemoryLimit option raises. A shorter snippet needs less memory, and so does data that json.loads() reads "
    + "from a string in place of a long list or dict literal (the compiler's message: MemoryError)";

  async function compileWithWarnings(source) {
    if (typeof source !== "string") throw new TypeError("expected Python source text");
    const [, compilerModule, lib] = await prepare();
    const files = new Map();
    for (const [path, bytes] of lib) files.set(`${HOME}/lib/${path}`, bytes);
    const output = [], diagnostics = [];
    const wasi = new MemoryWasi({
      args: ["wasm_from_source", "-", "-"], env: { ...compilerEnv, PYSTACHY_HOME: HOME, PWD: "/" }, files,
      stdin: encoder.encode(source), stdout: (b) => output.push(b),
      stderr: (b) => { diagnostics.push(b); compilerStderr?.(b); },
    });
    const status = await runProgramAsync(compilerModule, undefined, {
      wasi, io: wasi.getImportObject().wasi_snapshot_preview1, writeError: (text) => diagnostics.push(encoder.encode(text)),
      memoryLimit: compileMemoryLimit, memoryLimitOf: ["compileMemoryLimit", "compiler"],
    });
    const { warnings, message } = compilerDiagnostics(decoder.decode(joined(diagnostics)));
    if (status !== 0) {
      // (a line of MemoryError alone is the runtime's report of an allocation that failed, here
      // the compiler's: this step does not run the snippet's program)
      const error = message === "MemoryError" ? outOfMemory : message || `Wasm compilation exited with ${status}`;
      throw Object.assign(new Error(error), { code: status, warnings });
    }
    return { module: await compiled(joined(output), warnings), warnings };
  }

  const compile = async (source) => (await compileWithWarnings(source)).module;

  async function run(module, {
    args = ["program"], env = {}, stdin = "", stdout = () => {}, stderr = () => {}, tools, files = new Map(), memoryLimit,
  } = {}) {
    checkTools(tools);
    checkMemoryLimit(memoryLimit);
    checkFiles(files);
    const [runtimeModule] = await prepare();
    const wasi = new MemoryWasi({ args, env, files, stdin: typeof stdin === "string" ? encoder.encode(stdin) : stdin, stdout, stderr });
    return runProgramAsync(await load(module), runtimeModule, {
      wasi, io: wasi.getImportObject().wasi_snapshot_preview1, tools, memoryLimit, writeError: (text) => stderr(encoder.encode(text)),
    });
  }

  // Compile and run WARMUP, so later calls skip V8's first compile of the functions they share
  // with it (V8 compiles a Wasm function when it first runs) and, on this thread, its optimization
  // of the compiler's longest functions, which an import makes it start; rejects if WARMUP fails.
  async function warm() {
    const status = await run(await compile(WARMUP), { tools: new Map([["warm", () => "a\nb,c"]]) });
    if (status !== 0) throw new Error(`the code mode warmup exited with ${status}`);
  }

  return { compile, compileWithWarnings, run, warm, codeMode: async (source, options) => run(await compile(source), options) };
}

// A snippet with a tool call, a class, a typed function, a dict, a comprehension and str methods
const WARMUP = `from codemode import call
import json
class Item:
    def __init__(self, name: str, count: int) -> None:
        self.name = name
        self.count = count
def tally(names: list[str]) -> dict[str, int]:
    seen: dict[str, int] = {}
    for name in names:
        seen[name] = seen.get(name, 0) + len(name.strip().split(","))
    return seen
items = [Item(name, i) for i, name in enumerate(call("warm", "").split("\\n"))]
print(tally([item.name for item in items]), sum(item.count for item in items), f"{len(items)}", json.loads("[1, 2.5]"))
`;
