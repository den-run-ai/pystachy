// Link a program to Pystachy's shared WASI reactor, or start a WASI command, and run it: the part
// of a Wasm host that needs no Node API, which run.mjs (Node) and web.mjs (browsers) share.
import { toolImports } from "./tools.mjs";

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

function missingDispatcher(name) {
  return () => { throw new Error(`${name}: the program has no such dispatcher`); };
}

// Run module, a WASI command or a program for runtimeModule (the reactor, which a program's
// "pystachy.data" section asks for), and return its exit status. wasi has node:wasi's start()
// and initialize(); io is its preview1 import object, whose proc_exit a reactor's run replaces.
// writeError(text) reports what ends a run early: an engine trap (status 134) or no room for
// the program's data (status 1).
export function runProgram(module, runtimeModule, { wasi, io, tools, writeError }) {
  const [section] = WebAssembly.Module.customSections(module, "pystachy.data");
  const imports = { wasi_snapshot_preview1: io };
  const trap = (error) => {
    writeError(`wasm trap: ${error?.message ?? error}\n`);
    return 134;
  };
  if (section === undefined) {
    const command = new WebAssembly.Instance(module, {
      ...imports,
      codemode: toolImports(tools, () => command.exports.memory),
    });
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
  const runtime = new WebAssembly.Instance(runtimeModule, {
    ...imports,
    codemode: toolImports(tools, () => runtime.exports.memory),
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
  });
  wasi.initialize(runtime);
  const size = reader(section)();
  const data = runtime.exports.malloc(Math.max(size, 8)) >>> 0;
  if (data === 0) {
    writeError("MemoryError: no room for the program's data\n");
    return 1;
  }
  program = new WebAssembly.Instance(module, {
    env: {
      memory: runtime.exports.memory, data: new WebAssembly.Global({ value: "i32" }, data), pystachy_exception: tag,
    },
    rt: runtime.exports,
  });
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
