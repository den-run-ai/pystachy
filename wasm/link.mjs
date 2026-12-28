// Link a program to Pystachy's shared WASI reactor, or start a WASI command, and run it: the part
// of a Wasm host that needs no Node API, which run.mjs (Node) and web.mjs (browsers) share.
import { toolImports } from "./tools.mjs";

// Node's default worker inheritance handles process-wide V8 flags (passing
// --max-old-space-size explicitly throws ERR_WORKER_INVALID_EXEC_ARGV). A host
// using --input-type must override it for a file worker. Keep warning controls
// there so node:wasi's experimental warning stays out of program stderr.
export function nodeWorkerOptions(argv) {
  // Deep Python calls can exceed V8's default stack of under 1 MiB.
  const options = { resourceLimits: { stackSizeMb: 256 } };
  if (argv.some((a) => /^--input-type(?:=|$)/.test(a))) {
    options.execArgv = argv.filter((a, i) =>
      a === "--no-warnings" || /^--disable-warning(?:=|$)/.test(a) || argv[i - 1] === "--disable-warning");
  }
  return options;
}

// A reader of the unsigned LEB128 integers in a Pystachy custom section.
export function reader(section) {
  const bytes = new Uint8Array(section);
  let offset = 0;
  return () => {
    let value = 0;
    for (let shift = 0; shift < 35 && offset < bytes.length; shift += 7) {
      const byte = bytes[offset++];
      if (shift === 28 && byte > 15) break;
      value += (byte & 0x7f) * 2 ** shift;
      if ((byte & 0x80) === 0) return value;
    }
    throw new Error("invalid wasm32 integer in Pystachy custom section");
  };
}

// runtime.c's tracebacks: the engine's stack, which only the host can read. trace keeps the stack
// of a raise; frames gives the kept one's, or the current stack's, program frames, innermost
// first, each as its call's offset in the program's module (the frames whose module is not the
// one calling these imports); lines copies the program's pystachy.lines section (tir_wasm.py).
// Only V8 (Node, Chromium, Deno) lets a host read Wasm frames' offsets; elsewhere frames finds
// none, as run_wasmtime.py does, and a traceback names only the line that raised.
function traceImports(program, getMemory) {
  const [lines] = WebAssembly.Module.customSections(program, "pystachy.lines");
  let kept;
  function capture() {
    if (typeof Error.captureStackTrace !== "function") return undefined;
    const limit = Error.stackTraceLimit;
    const holder = {};
    Error.stackTraceLimit = 5000; // (the runtime keeps 4,096 frames, as on native builds)
    try {
      Error.captureStackTrace(holder, capture);
    } finally {
      Error.stackTraceLimit = limit;
    }
    return holder; // (V8 formats holder.stack when it is first read)
  }
  function offsets(holder) {
    if (holder === undefined) return [];
    const prepare = Error.prepareStackTrace;
    let sites;
    Error.prepareStackTrace = (_, callSites) => callSites;
    try {
      sites = holder.stack;
    } finally {
      Error.prepareStackTrace = prepare;
    }
    if (!Array.isArray(sites)) return [];
    // (V8 names a module's frames wasm://wasm/HASH, or the URL compileStreaming read it from: both
    // print as NAME:wasm-function[INDEX]:0xOFFSET)
    const wasm = sites.filter((site) => /:wasm-function\[\d+\]:0x[0-9a-f]+\)?$/.test(String(site)));
    const caller = wasm[0]?.getFileName();
    return wasm.filter((site) => site.getFileName() !== caller).map((site) => site.getPosition());
  }
  return {
    trace() {
      if (lines !== undefined) kept = capture();
    },
    frames(fromKept, at, max) {
      const found = offsets(fromKept && kept !== undefined ? kept : capture()).slice(0, max >>> 0);
      new Uint32Array(getMemory().buffer, at >>> 0, found.length).set(found);
      return found.length;
    },
    lines(to, size) {
      if (lines === undefined) return 0;
      if (to !== 0 && size >>> 0 === lines.byteLength) new Uint8Array(getMemory().buffer, to >>> 0, size >>> 0).set(new Uint8Array(lines));
      return lines.byteLength;
    },
  };
}

// What a compiler wrote to stderr, as text, in whole lines. warnings: the lines that warn
// ("pystachy: warning: ..." or "FILE:LINE: warning: ..."), each with its newline, "" when none.
// message: the other lines (an error), without a final newline. Neither holds the records that
// PYSTACHY_TIMING=1 asks for ("pystachy-timing\t..."): every host of code mode reports a
// compilation's warnings and its error with this.
export function compilerDiagnostics(text) {
  const warnings = [], others = [];
  for (const line of text.split("\n")) {
    if (line.startsWith("pystachy-timing\t")) continue;
    const at = line.indexOf(": warning: "), error = line.indexOf(": error: ");
    const warns = at >= 0 && (error < 0 || at < error) && /^(?:pystachy(?: [^:]*)?|.*:\d+)$/.test(line.slice(0, at));
    (warns ? warnings : others).push(line);
  }
  return { warnings: warnings.map((line) => `${line}\n`).join(""), message: others.join("\n").trimEnd() };
}

// (Node's code for an option out of its range: run.mjs's guest threads pass on a code, not a class)
const outOfRange = (message) => Object.assign(new RangeError(message), { code: "ERR_OUT_OF_RANGE" });

// A host's cap on a guest's linear memory, in bytes: undefined (none) or a positive integer up
// to wasm32's 4 GiB. option: the host's option that sets it, which the error names.
export function checkMemoryLimit(memoryLimit, option = "memoryLimit") {
  if (memoryLimit === undefined) return;
  if (!Number.isSafeInteger(memoryLimit) || memoryLimit <= 0 || memoryLimit > 2 ** 32) {
    throw outOfRange(`${option} must be a positive integer number of bytes, at most 2 ** 32`);
  }
}

// Give the cap to the module that owns the memory (a command or the reactor), before its
// constructors run: past it the C library's malloc fails (wasi_stubs.c's sbrk). A module built
// before caps, or one whose memory starts larger, is refused: the error names the host's option
// that set the cap and whose memory it is (memoryLimitOf, below).
function capMemory(instance, memoryLimit, [option, owner]) {
  if (memoryLimit === undefined) return;
  const cap = instance.exports.pys_wasi_memory_cap;
  if (typeof cap !== "function") throw new Error("this module cannot cap its memory: rebuild it with wasm/build.sh");
  const size = instance.exports.memory.buffer.byteLength;
  if (size > memoryLimit) throw outOfRange(`${option} is below the ${owner}'s initial memory of ${size} bytes`);
  cap(Math.floor(memoryLimit / 65536));
}

function missingDispatcher(name) {
  return () => { throw new Error(`${name}: the program has no such dispatcher`); };
}

// Run module, a WASI command or a program for runtimeModule (the reactor, which a program's
// "pystachy.data" section asks for), and return its exit status. wasi has node:wasi's start()
// and initialize(); io is its preview1 import object, whose proc_exit a reactor's run replaces.
// writeError(text) reports what ends a run early: an engine trap (status 134) or no room for
// the program's data (status 1). memoryLimit optionally caps the guest's memory in bytes;
// memoryLimitOf, [the host's option that sets it, whose memory it caps], words its errors
// (default: a program's own memoryLimit; web.mjs's compiles give compileMemoryLimit).
export function runProgram(module, runtimeModule, options) {
  const steps = linked(module, runtimeModule, options);
  let step = steps.next();
  while (!step.done) step = steps.next(new WebAssembly.Instance(step.value[0], step.value[1]));
  return step.value;
}

// runProgram, instantiating each module asynchronously: a browser's main thread instantiates
// a module over 8 MB (the source compiler's) only so.
export async function runProgramAsync(module, runtimeModule, options) {
  const steps = linked(module, runtimeModule, options);
  let step = steps.next();
  while (!step.done) step = steps.next(await WebAssembly.instantiate(step.value[0], step.value[1]));
  return step.value;
}

// runProgram's steps: each instantiation it needs it yields as [module, imports], and resumes
// with the instance.
function* linked(module, runtimeModule, { wasi, io, tools, writeError, memoryLimit, memoryLimitOf = ["memoryLimit", "guest"] }) {
  checkMemoryLimit(memoryLimit, memoryLimitOf[0]);
  const [section] = WebAssembly.Module.customSections(module, "pystachy.data");
  const imports = { wasi_snapshot_preview1: io };
  const trap = (error) => {
    writeError(`wasm trap: ${error?.message ?? error}\n`);
    return 134;
  };
  if (section === undefined) {
    const command = yield [module, {
      ...imports,
      codemode: toolImports(tools, () => command.exports.memory),
      pystachy: traceImports(module, () => command.exports.memory),
    }];
    capMemory(command, memoryLimit, memoryLimitOf);
    try {
      return wasi.start(command);
    } catch (error) {
      return trap(error);
    }
  }

  // A reactor uses initialize(), so WASI's start() cannot handle proc_exit for us.
  const exit = {};
  let status = 0;
  io.proc_exit = (code) => {
    status = code >>> 0;
    throw exit;
  };
  const hasHandlers = WebAssembly.Module.customSections(module, "pystachy.eh").length > 0;
  if (hasHandlers && !WebAssembly.Module.imports(runtimeModule).some(
    ({ module, name, kind }) => module === "program" && name === "raise" && kind === "function",
  )) {
    throw new Error("this program requires a runtime with catchable exceptions. Rebuild with wasm/build.sh runtime-wasm");
  }
  const tag = hasHandlers ? new WebAssembly.Tag({ parameters: ["i32"] }) : undefined;
  let program;
  // The runtime rethrows an escaped exception once to start its uncaught report.
  // Only that first unwind falls through to C. Python called by the report or
  // by pys_finish (including atexit) still uses the guest's catchable tag.
  let reportUnwind = false;
  const runtime = yield [runtimeModule, {
    ...imports,
    codemode: toolImports(tools, () => runtime.exports.memory),
    pystachy: traceImports(module, () => runtime.exports.memory),
    program: {
      raise(pointer) {
        if (reportUnwind) reportUnwind = false;
        else if (hasHandlers) throw new WebAssembly.Exception(tag, [pointer]);
      },
      init() {
        if (hasHandlers) runtime.exports.pys_eh_on();
        program.exports.init();
      },
    },
    env: {
      pys_obj_eq: missingDispatcher("pys_obj_eq"),
      pys_obj_cmp: missingDispatcher("pys_obj_cmp"),
      pys_obj_repr: missingDispatcher("pys_obj_repr"),
    },
  }];
  capMemory(runtime, memoryLimit, memoryLimitOf);
  wasi.initialize(runtime);
  const size = reader(section)();
  const data = runtime.exports.malloc(Math.max(size, 8)) >>> 0;
  if (data === 0) {
    writeError("MemoryError: no room for the program's data\n");
    return 1;
  }
  program = yield [module, {
    env: {
      memory: runtime.exports.memory, data: new WebAssembly.Global({ value: "i32" }, data), pystachy_exception: tag,
    },
    rt: runtime.exports,
  }];
  const [relocs] = WebAssembly.Module.customSections(module, "pystachy.reloc");
  if (relocs !== undefined) {
    const leb = reader(relocs);
    const view = new DataView(runtime.exports.memory.buffer);
    for (let n = leb(); n > 0; n--) {
      const offset = leb();
      if (offset + 4 > size) throw new Error("relocation outside Pystachy data");
      const at = data + offset;
      view.setUint32(at, view.getUint32(at, true) + data, true);
    }
  }
  try {
    if (!hasHandlers) return runtime.exports.pys_wasi_run();
    const stack = runtime.exports.__stack_pointer;
    const entryStack = stack.value;
    let uncaught;
    for (;;) {
      try {
        if (uncaught === undefined) return runtime.exports.pys_wasi_run();
        reportUnwind = true;
        runtime.exports.pys_throw(uncaught); // noreturn
        throw new Error("pys_throw returned from uncaught exception handling");
      } catch (error) {
        if (!(error instanceof WebAssembly.Exception && error.is(tag))) throw error;
        uncaught = error.getArg(tag, 0);
        stack.value = entryStack; // unwinding skipped the C stack epilogues
      }
    }
  } catch (error) {
    return error === exit ? status : trap(error);
  }
}
