// Code mode on worker threads: web.mjs's compiler and guests run on Web Workers (browsers)
// or Node's worker threads, so the thread that creates the host (a page's main thread) keeps
// running. A guest's tool call blocks its worker with Atomics.wait until this thread replies
// through shared memory: a tool may answer with a promise, and a deadline ends a run by
// terminating its worker. In a browser, SharedArrayBuffer needs a cross-origin isolated page
// (Cross-Origin-Opener-Policy: same-origin and Cross-Origin-Embedder-Policy: require-corp).
// The same file is the workers' script.
import { checkMemoryLimit, nodeWorkerOptions } from "./link.mjs";
import { COMPILE_MEMORY_LIMIT, checkFiles, createWebCodeMode, load, loadArtifacts } from "./web.mjs";

const encoder = new TextEncoder();
// (ignoreBOM: a reply that starts with U+FEFF keeps it, as tools.mjs does)
const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
const REPLY = 1, FAILED = 2; // control[0] after a reply: its bytes, or an error's message
const MAX_REPLY = 64 * 1024 * 1024; // a tool's reply, in UTF-8 bytes

function timedOut(ms) {
  return Object.assign(new Error(`Script execution timed out after ${ms}ms`), { code: "ERR_SCRIPT_EXECUTION_TIMEOUT" });
}

const NODE = typeof process !== "undefined" && typeof process.versions?.node === "string";

// A worker running script, with a Web Worker's postMessage, terminate, onmessage and onerror: on
// Node, a worker thread behind those names.
async function startWorker(script) {
  if (!NODE) return Object.assign(new Worker(script, { type: "module" }), { ref() {}, unref() {} });
  const { Worker: NodeWorker } = await import("node:worker_threads");
  const thread = new NodeWorker(script, {
    workerData: { pystachyCodeMode: true }, ...nodeWorkerOptions(process.execArgv),
  });
  const worker = {
    onmessage: null, onerror: null,
    postMessage: (message) => thread.postMessage(message),
    terminate: () => thread.terminate(),
    // (an idle thread does not keep Node running; a busy one does, until its reply)
    ref: () => thread.ref(),
    unref: () => thread.unref(),
  };
  thread.on("message", (data) => worker.onmessage?.({ data }));
  thread.on("error", (error) => worker.onerror?.({ message: String(error?.message ?? error) }));
  thread.on("exit", (code) => worker.onerror?.({ message: `exited with ${code}` }));
  return worker;
}

// A shared buffer for replies: growable where the engine can grow one, else of the largest size.
function replyBuffer() {
  return "grow" in SharedArrayBuffer.prototype
    ? new SharedArrayBuffer(65536, { maxByteLength: MAX_REPLY }) : new SharedArrayBuffer(MAX_REPLY);
}

// createWebCodeMode's compile, compileWithWarnings, run and codeMode, each on a worker. run also takes
// executionTimeoutMs, a positive integer: expiry during instantiation, execution or a tool call,
// a pending promise's too, rejects with ERR_SCRIPT_EXECUTION_TIMEOUT and ends that worker.
// stdout and stderr receive their chunks on this thread, in order and before run resolves, and
// one that throws rejects run with its error and ends that worker; files
// gets the program's changes when it ends (none, when a deadline ends it). Idle workers stay for
// later calls; close() ends them.
export function createWorkerCodeMode({
  runtime, compiler, library, compilerEnv = {}, compileMemoryLimit = COMPILE_MEMORY_LIMIT, script = new URL(import.meta.url),
}) {
  checkMemoryLimit(compileMemoryLimit, "compileMemoryLimit");
  if (typeof SharedArrayBuffer !== "function" || globalThis.crossOriginIsolated === false) {
    throw new Error("worker code mode needs a cross-origin isolated page (COOP same-origin, COEP require-corp) for SharedArrayBuffer");
  }
  let ready;
  const prepare = () => {
    ready ??= loadArtifacts({ runtime, compiler, library }).catch((error) => {
      ready = undefined;
      throw error;
    });
    return ready;
  };
  const idle = [];

  async function take() {
    const found = idle.pop();
    if (found !== undefined) return found;
    const [runtimeModule, compilerModule, lib] = await prepare();
    const worker = await startWorker(script);
    const control = new Int32Array(new SharedArrayBuffer(8)), data = replyBuffer();
    worker.postMessage({ runtime: runtimeModule, compiler: compilerModule, library: lib, compilerEnv, compileMemoryLimit, control, data });
    return { worker, control, data };
  }

  // Send one request to a worker; settle with what it answers, serving its tool calls meanwhile.
  async function request(message, { tools, stdout = () => {}, stderr = () => {}, executionTimeoutMs } = {}) {
    const guest = await take();
    const { worker, control, data } = guest;
    worker.ref();
    return new Promise((resolve, reject) => {
      let done = false, timer;
      function finish(settle, value, reuse) {
        done = true;
        clearTimeout(timer);
        worker.onmessage = worker.onerror = null;
        if (reuse) {
          worker.unref();
          idle.push(guest);
        } else worker.terminate();
        settle(value);
      }
      function reply(state, text) {
        if (done) return; // (a promise that settles after the run ended, whose worker is gone)
        let bytes = encoder.encode(text);
        if (bytes.length > MAX_REPLY) state = FAILED, bytes = encoder.encode(`a tool's reply exceeds ${MAX_REPLY} bytes`);
        if (bytes.length > data.byteLength) data.grow(bytes.length);
        new Uint8Array(data, 0, bytes.length).set(bytes);
        Atomics.store(control, 1, bytes.length);
        Atomics.store(control, 0, state);
        Atomics.notify(control, 0);
      }
      function answer(name, value) {
        if (typeof value === "string" && value.isWellFormed()) reply(REPLY, value);
        else reply(FAILED, `tool ${name} must return a Unicode string`);
      }
      worker.onmessage = ({ data: m }) => {
        if (m.stdout !== undefined || m.stderr !== undefined) {
          // (a callback that throws ends the run: the guest does not wait for its output's
          // delivery, so its worker goes rather than settle later or serve another call)
          try {
            if (m.stdout !== undefined) stdout(m.stdout);
            else stderr(m.stderr);
          } catch (error) {
            finish(reject, error, false);
          }
          return;
        }
        if (m.tool !== undefined) {
          const tool = tools?.get(m.tool);
          if (typeof tool !== "function") return reply(FAILED, `no host tool named ${m.tool}`);
          let value;
          try {
            value = tool(m.payload);
          } catch (error) {
            return reply(FAILED, String(error?.message ?? error));
          }
          if (typeof value === "string") return answer(m.tool, value);
          Promise.resolve(value).then((settled) => answer(m.tool, settled), (error) => reply(FAILED, String(error?.message ?? error)));
          return;
        }
        if (m.error !== undefined) {
          const { message, ...rest } = m.error; // (code, and a failed compilation's warnings)
          for (const key of Object.keys(rest)) if (rest[key] === undefined) delete rest[key];
          // (a worker passes on a code, not a class: an option out of its range is a RangeError
          // here as on one thread, link.mjs's outOfRange)
          const Failure = rest.code === "ERR_OUT_OF_RANGE" ? RangeError : Error;
          finish(reject, Object.assign(new Failure(message), rest), true);
        }
        else finish(resolve, m.result, true);
      };
      worker.onerror = (event) => {
        event.preventDefault?.();
        finish(reject, new Error(`the code mode worker failed: ${event.message ?? event}`), false);
      };
      try {
        worker.postMessage(message);
      } catch (error) {
        finish(reject, error, true); // (nothing reached the worker, which stays idle)
        return;
      }
      if (executionTimeoutMs !== undefined) timer = setTimeout(() => finish(reject, timedOut(executionTimeoutMs), false), executionTimeoutMs);
    });
  }

  async function compile(source) {
    if (typeof source !== "string") throw new TypeError("expected Python source text");
    return request({ compile: source });
  }

  async function compileWithWarnings(source) {
    if (typeof source !== "string") throw new TypeError("expected Python source text");
    return request({ compile: source, warnings: true });
  }

  async function run(module, options = {}) {
    const { tools, stdout, stderr, files = new Map(), executionTimeoutMs, ...rest } = options;
    if (tools !== undefined && !(tools instanceof Map)) throw new TypeError("tools must be a Map of named functions");
    checkFiles(files);
    if (executionTimeoutMs !== undefined && !(Number.isSafeInteger(executionTimeoutMs) && executionTimeoutMs > 0)) {
      throw Object.assign(new RangeError("executionTimeoutMs must be a positive integer"), { code: "ERR_OUT_OF_RANGE" });
    }
    const names = tools === undefined ? undefined : [...tools].filter(([, f]) => typeof f === "function").map(([n]) => n);
    // (compiled here: a URL object cannot be posted, and a relative URL is this thread's)
    const program = await load(module);
    const result = await request({ run: program, names, files, options: rest }, { tools, stdout, stderr, executionTimeoutMs });
    files.clear();
    for (const [path, bytes] of result.files) files.set(path, bytes);
    return result.status;
  }

  // Warm count workers at once (web.mjs's warm), idle ones first, then new ones; they stay idle,
  // so as many concurrent calls skip a worker's start and V8's first compiles.
  async function warm(count = 1) {
    if (!(Number.isSafeInteger(count) && count > 0)) {
      throw Object.assign(new RangeError("count must be a positive integer"), { code: "ERR_OUT_OF_RANGE" });
    }
    await Promise.all(Array.from({ length: count }, () => request({ warm: true })));
  }

  return {
    compile, compileWithWarnings, run, warm,
    codeMode: async (source, options) => run(await compile(source), options),
    close() {
      for (const { worker } of idle.splice(0)) worker.terminate();
    },
  };
}

// A worker: the first message brings the artifacts and shared buffers; each later one compiles
// or runs, and its tool calls wait for the creating thread's replies. port: the worker's side of
// its channel, with postMessage and an onmessage to set.
function serve(port) {
  const postMessage = (message) => port.postMessage(message);
  let mode, control, data;
  function call(name, payload) {
    Atomics.store(control, 0, 0);
    postMessage({ tool: name, payload });
    Atomics.wait(control, 0, 0);
    const length = Atomics.load(control, 1);
    // (TextDecoder reads no shared memory: copy the reply out first)
    const text = decoder.decode(new Uint8Array(new Uint8Array(data, 0, length)));
    if (Atomics.load(control, 0) === FAILED) throw new Error(text);
    return text;
  }
  port.onmessage = async ({ data: m }) => {
    if (mode === undefined) {
      ({ control, data } = m);
      mode = createWebCodeMode({
        runtime: m.runtime, compiler: m.compiler, library: m.library, compilerEnv: m.compilerEnv, compileMemoryLimit: m.compileMemoryLimit,
      });
      return;
    }
    try {
      if (m.compile !== undefined) {
        return postMessage({ result: m.warnings === true ? await mode.compileWithWarnings(m.compile) : await mode.compile(m.compile) });
      }
      if (m.warm !== undefined) return postMessage({ result: await mode.warm() });
      const tools = m.names === undefined ? undefined : new Map(m.names.map((name) => [name, (payload) => call(name, payload)]));
      const status = await mode.run(m.run, {
        ...m.options, tools, files: m.files,
        stdout: (bytes) => postMessage({ stdout: bytes }),
        stderr: (bytes) => postMessage({ stderr: bytes }),
      });
      postMessage({ result: { status, files: m.files } });
    } catch (error) {
      postMessage({ error: { message: String(error?.message ?? error), code: error?.code, warnings: error?.warnings } });
    }
  };
}

if (typeof WorkerGlobalScope !== "undefined" && globalThis instanceof WorkerGlobalScope) serve(globalThis);
else if (NODE) {
  const { isMainThread, parentPort, workerData } = await import("node:worker_threads");
  if (!isMainThread && workerData?.pystachyCodeMode === true) {
    const port = { postMessage: (message) => parentPort.postMessage(message), onmessage: null };
    parentPort.on("message", (data) => port.onmessage({ data }));
    serve(port);
  }
}
