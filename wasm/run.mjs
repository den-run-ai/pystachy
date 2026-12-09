// Run a WASI command or a typed IR module on Pystachy's shared WASI reactor.
//   node wasm/run.mjs [--runtime RUNTIME.wasm] PROGRAM.wasm [ARGS...]
import { writeSync } from "node:fs";
import { readFile } from "node:fs/promises";
import process from "node:process";
import { pathToFileURL } from "node:url";
import { WASI } from "node:wasi";
import {
  isMainThread, MessageChannel, parentPort, receiveMessageOnPort, Worker, workerData,
} from "node:worker_threads";
import { checkMemoryLimit, runProgram } from "./link.mjs";
import { checkTools } from "./tools.mjs";

const defaultRuntime = new URL("../build/wasm/runtime.wasm", import.meta.url);

async function compile(source) {
  if (source instanceof WebAssembly.Module) return source;
  const bytes = typeof source === "string" || source instanceof URL ? await readFile(source) : source;
  return WebAssembly.compile(bytes);
}

// Guests run on worker threads with a 256 MiB stack. V8 allows under 1 MiB on a host's main
// thread: about 11,000 frames of a small recursive function, where Python's limit can allow more.
const STACK_MB = 256;

// Each runner retains only the compiled runtime module. A path or URL, bytes, or a compiled
// WebAssembly.Module is accepted for both arguments. Each call gets fresh WASI and Wasm state.
// args includes argv[0]. Embedded runs have no directory mounts and borrow their stdio fds.
export function createRunner(runtimeSource = defaultRuntime) {
  // (a guest thread takes about 25 ms to start: the first one starts now, while the caller compiles)
  if (idleGuests.length === 0) idleGuests.push(guestThread());
  return runner(runtimeSource, false);
}

// The repository's own tools as Wasm (the source compiler: codemode.mjs) see the host's files, as
// the CLI's programs do. Never give this runner a program that the host does not trust.
export function createFileRunner(runtimeSource = defaultRuntime) {
  if (idleGuests.length === 0) idleGuests.push(guestThread());
  return runner(runtimeSource, false, false, true);
}

// here: run on this thread, which the CLI and guest threads (below) do; files: mount the host's
// root directory, as the CLI does
function runner(runtimeSource, cli, here = cli, files = cli) {
  let compiledRuntime;
  async function run(source, {
    args = ["program"], env = {}, stdin = 0, stdout = 1, stderr = 2, tools, preopens, executionTimeoutMs, memoryLimit,
  } = {}) {
    if (preopens !== undefined) throw new TypeError("directory mounts are unavailable in embedded runs");
    checkTools(tools);
    checkMemoryLimit(memoryLimit);
    const { runInNewContext } = await import("node:vm");
    // vm validates a deadline as it does for the run's own timer
    if (executionTimeoutMs !== undefined) runInNewContext("0", {}, { timeout: executionTimeoutMs });
    const module = await compile(source);
    const [section] = WebAssembly.Module.customSections(module, "pystachy.data");
    let runtimeModule;
    if (section !== undefined) {
      // Concurrent first calls share compilation, and a failed load can be retried.
      compiledRuntime ??= compile(runtimeSource).catch((error) => {
        compiledRuntime = undefined;
        throw error;
      });
      runtimeModule = await compiledRuntime;
    }
    if (!here) {
      // (node:wasi takes each variable as a string, as a guest thread's run then does)
      const vars = Object.fromEntries(Object.entries(env).map(([k, v]) => [k, String(v)]));
      return onGuestThread(module, runtimeModule, { args, env: vars, stdin, stdout, stderr, memoryLimit }, tools, executionTimeoutMs, files);
    }
    const options = { args, env, stdin, stdout, stderr, tools, memoryLimit };
    if (executionTimeoutMs === undefined) return instantiateAndRun(module, runtimeModule, options);
    // V8 can interrupt synchronous Wasm and JS across this call. Loading and
    // compilation have already finished. A blocking native host call can delay return.
    const execute = () => instantiateAndRun(module, runtimeModule, options);
    return runInNewContext("execute()", { execute }, { timeout: executionTimeoutMs });
  }

  function instantiateAndRun(module, runtimeModule, { args, env, stdin, stdout, stderr, tools, memoryLimit }) {
    const wasi = new WASI({
      version: "preview1", args, env, preopens: files ? { "/": "/" } : {}, stdin, stdout, stderr, returnOnExit: true,
    });
    // Keep WASI calls behind JavaScript. Node 22 can crash on direct Wasm fast-API
    // calls into these native functions. The workaround stays local to this instance.
    const io = {};
    for (const [name, fn] of Object.entries(wasi.getImportObject().wasi_snapshot_preview1)) {
      io[name] = (...args) => fn(...args);
    }
    if (!cli) {
      // Node's WASI uses the actual host descriptors for guest fds 0..2. Only the host may
      // close them. No other descriptors are supplied to embedded runs.
      const close = io.fd_close, renumber = io.fd_renumber;
      const notSupported = 58; // WASI preview1 ENOTSUP
      io.fd_close = (fd) => (fd >>> 0) < 3 ? notSupported : close(fd);
      io.fd_renumber = (from, to) => (from >>> 0) < 3 || (to >>> 0) < 3 ? notSupported : renumber(from, to);
    }
    return runProgram(module, runtimeModule, { wasi, io, tools, memoryLimit, writeError: (text) => writeSync(stderr, text) });
  }
  return run;
}

async function main(argv) {
  let runtime = defaultRuntime;
  if (argv[0] === "--runtime" && argv.length > 1) {
    runtime = argv[1];
    argv = argv.slice(2);
  }
  if (!argv[0] || argv[0] === "--runtime") {
    writeSync(2, "usage: node wasm/run.mjs [--runtime RUNTIME.wasm] PROGRAM.wasm [ARGS...]\n");
    return 2;
  }
  return runner(runtime, true)(argv[0], {
    args: argv,
    env: { ...process.env, PWD: process.cwd() },
  });
}

// Embedded runs take an idle guest thread or start one. A thread returns to the pool after a
// run that ended normally, and is ended by a deadline. The caller's thread runs each tool while
// the guest waits for its reply, or for the promise of a reply to settle. Idle threads do not
// keep the process alive.
const idleGuests = [];

// The host's Node options for a thread that runs this file: without those that give the main
// script as a string (-e, -p, --input-type), with which Node rejects a thread's file URL.
function threadArgv() {
  const out = [];
  const argv = process.execArgv;
  for (let k = 0; k < argv.length; k++) {
    const a = argv[k];
    if (a === "-e" || a === "--eval" || a === "-p" || a === "--print" || a === "--input-type") k++;
    else if (!/^--(input-type|eval|print)=/.test(a)) out.push(a);
  }
  return out;
}

function guestThread() {
  const signal = new SharedArrayBuffer(4);
  const { port1, port2 } = new MessageChannel();
  const worker = new Worker(new URL(import.meta.url), {
    workerData: { pystachyGuest: true, signal, replies: port2 }, transferList: [port2],
    resourceLimits: { stackSizeMb: STACK_MB }, execArgv: threadArgv(),
  });
  worker.unref();
  const guest = { worker, wake: new Int32Array(signal), replies: port1 };
  // (a thread that fails or exits while idle, as one that cannot start does, leaves the pool;
  // during a run the run's own listeners report it)
  const drop = () => {
    const k = idleGuests.indexOf(guest);
    if (k >= 0) idleGuests.splice(k, 1);
  };
  worker.on("error", drop);
  worker.on("exit", drop);
  return guest;
}

function timedOut(ms) {
  return Object.assign(new Error(`Script execution timed out after ${ms}ms`), { code: "ERR_SCRIPT_EXECUTION_TIMEOUT" });
}

async function onGuestThread(module, runtimeModule, options, tools, timeoutMs, files) {
  const { runInNewContext } = await import("node:vm");
  const guest = idleGuests.pop() ?? guestThread();
  const { worker, wake, replies } = guest;
  worker.ref();
  return new Promise((resolve, reject) => {
    const deadline = timeoutMs === undefined ? undefined : performance.now() + timeoutMs;
    let timer, done = false;
    function finish(settle, value, reuse) {
      done = true;
      clearTimeout(timer);
      worker.off("message", message);
      worker.off("error", failed);
      worker.off("exit", exited);
      if (reuse) {
        worker.unref();
        idleGuests.push(guest);
      } else {
        worker.terminate();
      }
      settle(value);
    }
    function stop() {
      finish(reject, timedOut(timeoutMs), false);
    }
    function message(m) {
      if (m.tool === undefined) {
        if (m.error === undefined) finish(resolve, m.status, true);
        else finish(reject, Object.assign(new Error(m.error.message), m.error.code ? { code: m.error.code } : {}), true);
        return;
      }
      // a deadline also interrupts a tool that is still running when it passes
      const call = () => tools.get(m.tool)(m.payload);
      let value;
      try {
        value = deadline === undefined ? call()
          : runInNewContext("call()", { call }, { timeout: Math.max(1, Math.ceil(deadline - performance.now())) });
      } catch (error) {
        if (error?.code === "ERR_SCRIPT_EXECUTION_TIMEOUT") return stop();
        return reply({ error: String(error?.message ?? error) });
      }
      // Any other reply may be a promise of one. The guest waits while it settles, and the
      // run's timer still ends the run at the deadline.
      if (typeof value === "string") return reply({ value });
      Promise.resolve(value).then(
        (settled) => reply({ value: settled }),
        (error) => reply({ error: String(error?.message ?? error) }),
      );
    }
    function reply(m) {
      if (done) return; // (a promise that settles after the run ended, whose thread is gone)
      try {
        replies.postMessage(m);
      } catch {
        replies.postMessage({ value: undefined });
      }
      Atomics.store(wake, 0, 1);
      Atomics.notify(wake, 0);
    }
    function failed(error) {
      finish(reject, error, false);
    }
    function exited(code) {
      finish(reject, new Error(`the guest thread exited with status ${code}`), false);
    }
    worker.on("message", message);
    worker.on("error", failed);
    worker.on("exit", exited);
    const names = tools === undefined ? undefined : [...tools].filter(([, f]) => typeof f === "function").map(([n]) => n);
    try {
      worker.postMessage({ module, runtimeModule, options, names, files });
    } catch (error) {
      finish(reject, error, true); // (nothing reached the thread, which stays idle)
      return;
    }
    if (timeoutMs !== undefined) timer = setTimeout(stop, timeoutMs);
  });
}

// A guest thread: each tool call posts the request, then blocks until the caller's thread
// replies, so the guest's synchronous import returns the tool's result, a promise's too.
function serveGuests({ signal, replies }) {
  const wake = new Int32Array(signal);
  parentPort.on("message", ({ module, runtimeModule, options, names, files }) => {
    const tools = names === undefined ? undefined : new Map(names.map((name) => [name, (payload) => {
      parentPort.postMessage({ tool: name, payload });
      Atomics.wait(wake, 0, 0);
      Atomics.store(wake, 0, 0);
      const reply = receiveMessageOnPort(replies).message;
      if (reply.error !== undefined) throw new Error(reply.error);
      return reply.value;
    }]));
    runner(runtimeModule, false, true, files)(module, { ...options, tools }).then(
      (status) => parentPort.postMessage({ status }),
      (error) => parentPort.postMessage({ error: { message: String(error?.message ?? error), code: error?.code } }),
    );
  });
}

// The CLI also runs its guest on such a thread. The guest's stdio is the process's descriptors either way.
if (!isMainThread && workerData?.pystachyGuest) {
  serveGuests(workerData);
} else if (!isMainThread && workerData?.pystachyRun) {
  process.exit(await main(workerData.argv));
} else if (import.meta.main ?? (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url)) {
  const worker = new Worker(new URL(import.meta.url), {
    workerData: { pystachyRun: true, argv: process.argv.slice(2) }, resourceLimits: { stackSizeMb: STACK_MB },
    execArgv: threadArgv(),
  });
  worker.on("error", (error) => writeSync(2, `${error?.stack ?? error}\n`));
  process.exitCode = await new Promise((resolve) => worker.on("exit", resolve));
}
