# WebAssembly

This directory builds Pystachy programs for `wasm32-wasi` (WASI preview 1) and runs them
under Node or Wasmtime. Short typed programs can reach WebAssembly directly from finalized typed IR or
through LLVM. Both routes use the same runtime (`runtime.c` and `runtime.py`).

## Build and run

The toolchain is the LLVM 18 that the native build uses, plus Ubuntu's `lld-18`, `wasi-libc` and
`libclang-rt-18-dev-wasm32` packages (or `WASI_SYSROOT`), and Node 22 or later.

```sh
make                                     # the native compiler, which emits the IR
wasm/build.sh runtime                    # build/wasm/runtime.o and stubs.o, once
wasm/build.sh program prog.py prog.wasm  # the program's IR, compiled and linked
node --disable-warning=ExperimentalWarning wasm/run.mjs prog.wasm ARGS...
tests/run.sh ./pystachy wasm tests/programs/apps/ouro2_*.py   # the corpus's wasm mode
```

Node 22.23 (V8 12.4) crashed with SIGSEGV in its optimized fast calls of WASI functions: every
time after a program wrote 48 files of 1 MiB buffers (`io_dropped_buffers`), and now and then
under load, about ten programs per corpus run. The runner wraps each WASI import in a
JavaScript function. This avoids the affected fast-call path within the guest and leaves
the embedding process's V8 flags alone.

Both runners run the guest on a worker thread with a 256 MiB stack. On Node's
main thread, V8 allows under 1 MiB, about 11,000 frames of a small recursive function, so a
program that raised `sys.setrecursionlimit()` trapped where native code raises
`RecursionError`. The runtime's stack floor bounds only the 8 MiB linear-memory stack:
recursion past the engine's own stack still traps (status 134).

The Node runner and code mode use Node's default worker inheritance for process options
such as `--max-old-space-size=4096`. A host started with `--input-type` cannot pass that
option to a worker loaded from a file. In that case the host passes only `--no-warnings`
and `--disable-warning` options to the worker.

`wasm/build.sh program` runs `pystachy ir FILE.py --target-platform wasi`, adapts the IR to wasm32 (`wasm32_ir.py`),
compiles it with `clang --target=wasm32-wasi -O2` and links it with `wasm-ld` against the
runtime. The link treats a signature mismatch as an error, because a mismatched call traps.
`spill_roots.py` then rewrites the linked command so the collector can find its references.

Both Wasm routes report `sys.platform == "wasi"` and fold platform branches for that target,
including when the compiler runs natively. Native commands keep the host platform. The LLVM
IR command's `--target-platform wasi` selects only those frontend decisions; the Wasm build
still adapts the data layout and links the WASI runtime. The native `platform_tests` fixture
deliberately imports a nonexistent module on other platforms, so its WASI rejection is listed
in `known_differences.txt`; `platform_target` checks target/runtime agreement on every route.

## Without LLVM: the typed IR emitter

`tir_wasm.py` compiles a program's typed IR module, as `tools/typed_ir_text.py print` writes
it, straight to a WebAssembly module. That module does not link the runtime: it imports the
memory, functions and recursion state of `runtime.wasm`, the same runtime objects linked once
as a WASI reactor, and `run.mjs` instantiates both. The emitter is written in the subset, so
`wasm/build.sh emitter` compiles it to a native executable.

```sh
wasm/build.sh runtime-wasm               # build/wasm/runtime.wasm
wasm/build.sh emitter                    # native source and module-text compilers
wasm/build.sh direct prog.py prog.wasm   # direct only, exit 3 on an unsupported operation
wasm/build.sh tir prog.py prog.wasm      # emitted, or through LLVM where the emitter refuses it
node --disable-warning=ExperimentalWarning wasm/run.mjs prog.wasm ARGS...
tests/run.sh ./pystachy wasm-tir tests/programs/apps/ouro2_*.py
```

Each typed IR value is a WebAssembly local, and so is a slot that only loads and stores
read. Values of one type whose lifetimes do not overlap share a local: V8 runs a long call's
loops in its baseline compiler, whose cost grows with a function's locals. Fixed-size tuple temporaries use the reactor's 16-byte-aligned stack. A
callee can recognize and copy a `*args` tuple before it escapes its caller.
Modules import the stack pointer for these frames, their landing pads and their roots (below).

A function's blocks follow its dominator tree, as in Ramsey's "Beyond Relooper"
(ICFP 2022): a loop header opens a `loop`, which its backward branches continue; a block that
two or more forward branches reach follows a `block` that they leave; any other block's code
lies where its one forward branch is. An irreducible CFG, such as a generator's resume
function entering its loops at their suspension points, keeps the earlier layout: its blocks
lie in order inside nested `block`s, and a backward branch sets the next block's index and
continues a `loop` around them, whose `br_table` dispatches it. Float division and
`math.sqrt` are Wasm instructions, calling the runtime only where Python raises. The emitter handles the operations
of scalar code, runtime calls, direct calls, globals, class fields, tuples and list items,
and constants (strings, tuples, field-name tables, class records, Protocol method tables), whose addresses
`run.mjs` relocates once it has allocated the program's data. Masked integer expressions such
as `(x * 33 + y) & 0xffffffff` use Wasm `i32` arithmetic when the compiler has reduced them
to 32 bits. The final widening preserves the unsigned result.

Python handlers can catch built-in and user-defined exceptions raised locally, by other
Python functions, or by the shared runtime. An exception class descriptor holds the indices
of its string, representation and optional exit callbacks in the reactor's function table.
When instantiating a module with descriptors, its Wasm start function appends these
callbacks after the runtime's entries. Rebuild older reactors with `wasm/build.sh runtime-wasm`
to enable table growth. For a call with an unwind edge, a typed Wasm catch restores the
reactor's stack pointer and branches to the landing pad in the finalized IR. The runtime
performs exception matching, cleanup and uncaught reporting, including `SystemExit`.
Each run has its own Python exception tag. Host tool failures and Wasm traps still end
the Node run with status 134. The direct exception fixtures in `wasm/test_codemode.mjs` have
been verified on Node 22.23.0 and 24.22.3.

Set `WASM_EH=standard` to emit standard `try_table` handlers for engines such as
Wasmtime (enable its exceptions proposal). Both the source and module-text frontends
emit these instructions directly. When LLVM 18/19 produces a WASI command with
exception handlers, the build runs Binaryen's `wasm-opt --emit-exnref` after linking,
with reference types enabled for its `exnref` blocks. CI runs it with Binaryen 132 from npm.
Commands without handlers need no conversion.
The default, `WASM_EH=legacy`, also supports early Node 22 releases whose engines
reject `try_table`. Both encodings use the same runtime and Python exception tag.

Typed containers can print, compare and hash user-defined objects. For example, a
`dict[Key, int]` can call `Key.__hash__` and `Key.__eq__` during lookup. The direct
emitter installs the finalized class helpers in the shared function table and gives the
reactor a row of callbacks for each static class ID. Exceptions raised by a callback
can unwind to a Python handler in the guest. Programs using these callbacks require
a reactor built with `wasm/build.sh runtime-wasm`.

Typed callables use the same function table. A closure keeps its environment and a
bound method keeps its receiver. An indirect call uses its finalized IR signature,
including its exception handler. Both hosts also run registered Python exit handlers
on normal return, on `sys.exit()` and while reporting an uncaught exception.

Generators start on first resume. Each instance has its own heap frame, which keeps the
next instruction, the producer's function-table index, its local slots and the tuples an
ordinary function would keep on its stack. At each suspension it saves the typed
temporary values needed on that edge. Resuming restores them before the successor block
selects its phi inputs. This allows different producers to share an `Iterator[T]`
interface. A generator that returns zeroes its slots, so its finished frame holds no
local's object, as CPython's holds none while the generator object stays bound. Where a
program has a yield whose closing runs code (in a `try`, a `with`
block, a `yield from` or a loop of its own), a loop leaves its generator through
`@wasm.gen.drop`, the native `pys.gen.drop`: a generator suspended at such a yield
resumes with the close command, so `GeneratorExit` runs its `finally` blocks. Where the
generator's body can recur, `@wasm.gen.drop.counted` runs that cleanup one recursion
frame deeper and reports what escapes it as unraisable. For programs using `send()` or
`throw()`, the frame also has space for the sent value and thrown exception. A new
generator rejects a non-None first send, as Python does.

Modules that opt in to [dynamic `Any`](../docs/dynamic-any.md) are emitted too. Their constant
boxes and `DynType`s take wasm32's offsets of runtime.c's records (`RTRECORDS`), and a
reference to the runtime's own data, such as int's `DynType`, imports its address, which the
module's start function stores. A def also takes each numeric parameter's identity box, and a
slot whose address a call takes lives in the function's frame on the reactor's stack. A class's
`!=` and its comparisons with another type's value run its `@o.ne` and `@o.x` helpers through a
second row of callbacks (`pys_wasi_set_dynamic_dispatch`).

[Promoting ints](../docs/python-int.md) are emitted as well. Such a value, `{i64, ptr}`, is two
locals: the 64-bit value, and the pointer to a wide one, which guest root frames keep. Calls
pass and return both; memory, a generator's frame included, holds them in two words, and the
runtime returns one through a 16-byte result in the caller's frame, as wasm32's C ABI returns a
struct. A generator's promise has the native layout's words for a wide yielded or returned int
and a yielded number's identity box. What the emitter cannot emit yet gets a named refusal.
`wasm/build.sh tir` then builds the program through LLVM, and `WASM_TIR_LOG` records the route
taken.
`WASM_DIRECT=0` refuses every module, for tests of that route.

The source compiler passes the finalized functions and declarations directly to the emitter.
`build/wasm/wasm_from_source SOURCE.py OUT.wasm` compiles a file in one process. Use `- -`
for UTF-8 source on stdin and binary Wasm on stdout. For existing module text, use
`build/wasm/tir_wasm MODULE.tir OUT.wasm`. The shell build runs the source compiler on
Python when the native executable is absent or older than a source it was built from. In
fallback mode a named refusal reuses the same compilation's LLVM IR. Input errors and
failed builds propagate to the caller.

## Calling tools from a Node host

Build the runtime and emitters once with the commands above. A host can then keep its
compiled runtime module across snippets. Each snippet gets fresh memory, globals and WASI
state. This example prints `open 2`.

```js
import { createCodeMode } from "./wasm/codemode.mjs";

const runPython = createCodeMode();
const tools = new Map([["issues", project => "closed\nopen\nopen"]]);
const status = await runPython(`
from codemode import call
states = call("issues", "pystachy").split("\\n")
print("open", states.count("open"))
`, { tools });
```

`codemode.call(name, payload) -> str` invokes one JavaScript function, which returns the
reply or a promise of it: the guest waits while it settles, so a tool can fetch or call
another service. Names, payloads and replies are Unicode strings. An unregistered name, a
callback exception or rejection, or an invalid reply traps the guest (status 134).
Compilation errors reject the call's promise.
An unsupported snippet takes the LLVM path using the same finalized IR and the checkout's
prebuilt runtime objects. The streaming fallback uses clang at `-O0` to reduce compile
latency on short scripts. Set `WASM_OPT=2` for longer-running computations. Hosts can set `fallback: false` to require direct compilation
and receive the named refusal as error code 3. That configuration needs no LLVM at run time.

The source compiler also runs as WebAssembly, so that configuration needs no native binary
either. `wasm/build.sh compiler-wasm` builds `build/wasm/wasm_from_source.wasm` (about 9 MB)
through LLVM. It collects garbage only at the compiler's safe points (`safepoint` in
`src/pystachy_compiler/utils.py`): before each statement, after each module's parse and for each
function the Wasm backend converts or emits, and within the long ones' phases. Its runtime starts no
other collection (`runtime.c`'s `WASI_GC_SAFEPOINTS`, which also collects after 16 MiB of allocation
rather than 32 MiB), so `spill_roots.py` keeps frames only around the calls that can reach a safe
point, about 7,100 of 161,000; frames around every call that can collect made the module four times
larger and its compiles up to six times slower. Without a fallback, as code mode compiles, the
backend releases the syntax trees and each function's typed IR as it converts them, and each
function's instructions once emitted. Measured locally with Node 22.23, a compile's linear memory at
its end was 16 MiB for a tool call, 30 MiB for `import json`, 64 MiB for `import re`, 136 MiB for
`tests/programs/library/lib_tomllib.py` and 160 MiB for `import logging`, against 18, 70, 534, 1,294
and 2,126 MiB without collecting.
A `compiler` path ending in `.wasm` runs it in the host's process, on a guest
thread that reads `lib/` and the source's imports from the host's files, as the CLI's programs
do. Where only that file is built, it is the default. It writes the same modules as the native
compiler. In a warm host on Linux x86-64, a short snippet took 9–24 ms to compile, against
4–8 ms for the native compiler, and the first call about 80 ms.

`createCodeMode({compiler, runtime, cwd, fallback})` accepts alternate artifact paths and a source
import directory. `createRunner(runtime)` in `run.mjs` accepts already compiled program
bytes, a file path or a `WebAssembly.Module`. Both hosts accept per-call `args` (including
argv[0]), `env`, `tools` and numeric `stdin`, `stdout`, `stderr` descriptors. Embedded
runs start with an empty environment and no directory mounts. Stdio defaults to the host
descriptors. The command-line runner exposes the host filesystem and environment.

For repeated source, compile once and pass the returned module to a runner. The
compiler reports `backend` (`"direct"` or `"llvm"`), `refusal` (the direct
emitter's diagnostic on fallback, otherwise `null`) and `warnings` (the compiler's warnings
on either route, one per line, otherwise `""`). A compilation that fails rejects with an
error whose `message` is the compiler's error and whose `warnings` are those that came
before it. The caller controls the
module's lifetime. Each execution supplies its own tools and starts with fresh
guest state.

```js
import { createCompiler } from "./wasm/codemode.mjs";
import { createRunner } from "./wasm/run.mjs";

const compile = createCompiler();
const run = createRunner();
const { module } = await compile('from codemode import call\nprint(call("lookup", "id"))');
await run(module, { tools: new Map([["lookup", id => "first"]]) });
await run(module, { tools: new Map([["lookup", id => "second"]]) });
```

Embedded guests run on a pool of worker threads that idle without keeping the process
alive. A thread takes about 25 ms to start, so `createRunner` starts the first one while the
caller compiles. Tools run on the calling thread while the guest waits for each reply, and
other work on that thread goes on while a tool's promise is pending. Both runner
APIs accept an optional positive integer `executionTimeoutMs` per call. Expiry
during instantiation, execution or a tool call, a pending promise's too, rejects the promise with
`ERR_SCRIPT_EXECUTION_TIMEOUT` and ends the guest's thread. Source compilation, linking and module
compilation occur before the timer starts, and no option times them. The compiler's work is held
to grow no faster than its source for the program shapes of `tools/scaling.py`, which
`tests/verify.sh` checks, among them defs nested in one another
([#2267](https://github.com/den-run-ai/pystachy/issues/2267)), and a compile's memory is capped
(`compileMemoryLimit`). A tool may already have performed external work.
A hard deadline over the complete request requires a separately supervised
process. The Node host has no fuel accounting or suspend/resume API.

Both runner APIs also accept `memoryLimit`, a cap in bytes on the guest's linear memory (whole
64 KiB pages of it, up to 4 GiB). The C library's `malloc` then cannot grow memory past it,
so a program that needs more ends with `MemoryError` and status 1, as a native build does when
the system has no more. A cap below the memory a guest starts with (about 12 MB for the
reactor) rejects the call with `ERR_OUT_OF_RANGE`, and so does one that is not a positive
integer. A module built before caps cannot take one, so the call is rejected: rebuild it with `wasm/build.sh`.

Run `node --no-warnings bench/startup/wasm.mjs 11` from the checkout to measure
source compilation, a fresh guest in a warm host, and source-to-exit latency in warm
and fresh Node processes. It checks a distinct snippet for every sample, covering hello,
a directly emitted tool-result filter, and two filters for the same JSON records.
The [typed filter](../bench/startup/wasm_json_filter.py) uses `json.loads` and narrows its
recursive `JSONValue` with `isinstance`; it runs directly, and so does the original `json`
benchmark, which uses the dynamic `Any` decoder. The typed decoder has the
[same integer and nesting limits](../docs/json.md) as on the native backend.

`node --no-warnings bench/startup/codemode_compile.mjs` measures what code mode's own compiler,
built as Wasm, takes to compile snippets a warm host has not seen: each round a fresh instance
and a distinct source, so no cache can serve it. It prints the median, 95th percentile and least
time per snippet, and checks that each snippet's program prints what CPython prints. Its
snippets call what they import from `json`, `re` and `logging`. `--stages` adds the compiler's
[stage timings](../docs/internals.md#compiler-stage-timings), including the Wasm backend's phases
and its collecting; their clock reads made `re` and `logging` compiles 10 to 20% slower.

## Deploying code mode

`wasm/build.sh package DIR` (or `node wasm/package.mjs DIR`) writes code mode as one
self-contained npm package, which runs in Node 22 or later and browsers without a
native binary, LLVM or a checkout: `index.mjs`, the five host modules below, `runtime.wasm`,
the source compiler as `compiler.wasm` (both without their DWARF and name sections),
`lib.bundle` (`lib/`'s Python files), the licenses, a `package.json` at `VERSION` and
`SHA256SUMS`. `npm pack DIR` makes its tarball. `wasm/test_package.mjs` packs it, installs the
tarball into an empty project and runs the package README's example by the package's name, and
CI uploads the directory as the `pystachy-npm` artifact, which the Release workflow publishes to
npm as `pystachy` ([releasing](../docs/releasing.md#publish-code-mode-to-npm)). The
[package's README](package/README.md) is its user guide.

```js
import { createCodeMode } from "pystachy";

const codeMode = createCodeMode();
const { status, stdout, stderr } = await codeMode.execute(source, {
  tools, executionTimeoutMs: 5000, memoryLimit: 256 << 20,
});
```

`createCodeMode` runs the compiler and programs on worker threads where shared memory allows:
in Node, and on a cross-origin isolated page, with `web_worker.mjs`, whose Node
threads have run.mjs's 256 MiB stack. Elsewhere it runs them on the calling thread with
`web.mjs`. `execute` resolves to the program's status and output as text, and a compile error
to its diagnostics, so an agent can retry. A compiled program that the JavaScript engine refuses
is a compile error too, with status 1: engines compile no function of more than 7,654,321 bytes
of code, and a long list or dict display's code can be longer. The error then says that the
program is too large and names the ways around it (`json.loads()` from a string, a tool, the
`files` map), ending with the engine's own message; `compile`, `compileWithWarnings` and
`codeMode` reject with it and code 1. The hosts below remain for callers that want
their own loading, callbacks or a single thread.

`createCodeMode` compiles with `PYSTACHY_DYNAMIC_ANY_FALLBACK=1`, so a snippet that the
compiler rejects compiles again with [dynamic `Any`](../docs/dynamic-any.md#falling-back-to-dynamic-any),
then with its `json.loads()` results as `Any` values. The retries run inside one compile:
each loads and parses the snippet again, and only a rejected snippet pays for them.

Every host reports a compilation's warnings the same way. `warnings` is the compiler's
warning lines, each with its newline and `""` when there are none: a retry's
(`pystachy: warning: retrying with ...`), a misplaced pragma's and, with
`PYSTACHY_IRCHECK=warn` in `compilerEnv`, what the
[typed IR check](../docs/typed-ir.md#validation) found
(`pystachy: warning: internal check failed in ...`). Code mode keeps that check on, and by
default what it finds fails the compilation, as an error that says it is the compiler's own
(`pystachy: error: internal check failed in ...`). The
records that `PYSTACHY_TIMING=1` asks for are not warnings: only `createWebCodeMode`'s
`compilerStderr` receives them. `compileWithWarnings(source)` resolves to
`{ module, warnings }`, and `execute`'s result has `warnings` when there are any. A
compilation that fails keeps the two apart as well: `execute` resolves with the error in
`stderr` and the retries before it in `warnings`, and `compile`, `compileWithWarnings` and
`codeMode` reject with an error whose `message` is the compiler's error and whose
`warnings` are those lines. `compile` resolves to the module and `codeMode` to the exit
status, so neither reports the warnings of a compilation that succeeds.

`createCodeMode({ dynamicAnyFallback: false })` turns the fallback off. A
`PYSTACHY_DYNAMIC_ANY_FALLBACK` in `compilerEnv` takes precedence over that option either
way: `"1"` falls back, and any other value does not.
`createWebCodeMode` and `createWorkerCodeMode` take the setting only from `compilerEnv`.
The [acceptance benchmark](../tests/codemode/README.md) measures how many snippets, written
as an agent writes them, compile and print what CPython prints; `wasm/test_package.mjs`
runs it.

Measured locally on Linux x86-64 with Node 22.23: the package is 12.7 MB, 2.8 MB as npm's
tarball and about 2.1 MB over HTTP with brotli. Once warm, a snippet that calls a tool compiled
and ran in 7–20 ms; the first call took 120–130 ms on worker threads, which start then, and
180–260 ms on the calling thread, mostly V8 compiling the compiler's Wasm functions as they first
run. `warm(count)` does that work ahead of time on `count` workers by compiling and running a
small program that imports `json`: warming took 290–320 ms on a worker and 1.1–1.2 s on the
calling thread, where V8's optimization of the compiler's longest functions otherwise delays a
later call by about a second; after it the first call took 15–20 ms. After `warm(2)`, two calls
at once took 6–11 ms rather than 35–50 ms, the cost of starting a second worker. Imports cost
compile time on every call: once warm, a snippet importing `json` compiled in about 50 ms and
one importing `re` in about 560 ms. Each compile's memory is capped at `compileMemoryLimit`
(256 MiB by default). A compiler past it writes `MemoryError` alone, as a program past its
`memoryLimit` does, so the host reports that compile's failure (status 1) in its own words: that
the compiler ran out of memory, which option raises its limit and what needs less memory.
The typed-IR check takes memory of its own on a long function
([#2275](https://github.com/den-run-ai/pystachy/issues/2275)), and
`PYSTACHY_IRCHECK=0` in `compilerEnv` turns the check off.
In a process that compiles once, V8's optimizing compiler takes more
memory than the compile itself: `node --liftoff-only` lowered such a process's peak for
`import json` from about 290 to 135 MiB, but made large compiles in a warm host slower (one that
imports `logging` took 4.6 s rather than 2.9 s).

## Code mode without Node

`web.mjs` compiles and runs snippets where Node's APIs are absent: in a browser page or Web
Worker, Deno, or Node itself. It runs the compiler built as Wasm and the program in the
calling thread, on `wasi.mjs`, a WASI that keeps files in memory and hands standard streams
to callbacks. A page can serve the package's files. This page prints `open 2`.

```js
import { createWebCodeMode } from "./web.mjs";

const mode = createWebCodeMode({
  runtime: "runtime.wasm", compiler: "compiler.wasm", library: "lib.bundle",
});
const decoder = new TextDecoder();
await mode.codeMode(`
from codemode import call
states = call("issues", "pystachy").split("\\n")
print("open", states.count("open"))
`, {
  tools: new Map([["issues", project => "closed\nopen\nopen"]]),
  stdout: bytes => console.log(decoder.decode(bytes)),
});
```

`compile(source)` resolves to a `WebAssembly.Module` and `run(module, options)` to the exit
status. Options are `args`, `env`, `stdin` (text or bytes), `stdout` and `stderr` callbacks,
`tools`, `files`, a `Map` of absolute paths to bytes that the program reads and may
change, and `memoryLimit`, as on Node. Each file's bytes are a `Uint8Array`, or another
array of single bytes, from any realm: a value of another type, such as a string or a
`Uint16Array`, rejects the call with a `TypeError` that names its path.
`createWebCodeMode`'s `compilerEnv` sets the compiler's
variables, such as `WASM_LINES=0`, and its `compilerStderr` callback receives what the compiler
writes to stderr, also when it succeeds. A snippet that the direct emitter refuses rejects with
code 3: there is no LLVM fallback. Tools must answer synchronously: a promise traps the guest,
which runs on the calling thread (the worker host below can wait for one). The program shares
the page's stack: in
Chromium a page held 5,000 frames of a small recursive function but not 10,000, where a
program that raises `sys.setrecursionlimit()` traps (status 134) and loses its buffered
output, as Node's main thread did before its guests moved to threads. In Chromium on Linux
x86-64, the first call took 139 ms with the modules' loading, then a short snippet compiled
in 6–13 ms and ran in 1–5 ms.

On a cross-origin isolated page (`Cross-Origin-Opener-Policy: same-origin`,
`Cross-Origin-Embedder-Policy: require-corp`), and in Node, `createWorkerCodeMode` in
`web_worker.mjs` takes the same arguments and runs the compiler and each program on a Web
Worker (in Node, a worker thread), so the page keeps running. A tool runs on the page while the guest waits for its reply through a
`SharedArrayBuffer`, so it may answer with a promise of up to 64 MiB of UTF-8. `run` also
takes `executionTimeoutMs`, which ends the run's worker at the deadline, as on Node, and
`stdout` and `stderr` receive their chunks on the page before `run` resolves. `files`
receives the program's changes when it ends. Idle workers serve later calls until `close()`.
In Chromium on Linux x86-64 the first call took about 130 ms, then a snippet compiled in
3–12 ms and ran in 1–5 ms. A worker held 4,000 frames of a small recursive function, not
4,500. `test_web.mjs` runs the examples above in Chromium through Playwright, which CI
installs (`playwright-core`, with the runner's Chrome), in both hosts.

## Calling tools from a Wasmtime host

Install `wasmtime==51.0.0` in the Python environment running the host. Build a program with
`WASM_EH=standard wasm/build.sh tir prog.py prog.wasm` so that any exception handlers use
standard `try_table` encoding. `python wasm/run_wasmtime.py prog.wasm ARGS...` runs the
result. Use `--runtime PATH` before the program name for a different reactor. Standalone
LLVM/WASI commands need only the program file.

```python
from pathlib import Path
from wasm.run_wasmtime import Runner

runner = Runner()
program = runner.compile(Path("prog.wasm").read_bytes())
status = runner.run(program, tools={"issues": lambda project: "closed\nopen\nopen"},
                    fuel=1_000_000, memory_limit=64 * 1024 * 1024)
```

Reuse the runner and compiled program across calls. Each call creates a fresh store with
its own tool grants, arguments (including argv[0]) and environment (empty by default).
The CLI inherits stdin. Embedded runs start with empty stdin unless the caller passes
`inherit_stdin=True`. Both interfaces inherit stdout and stderr and grant no directory mounts. The
Python API also accepts `stdout` and `stderr` file paths, truncating each file on each run.
`run` returns the unsigned 32-bit WASI exit status. The CLI exposes its low eight bits. Wasmtime traps and host callback errors propagate to
the Python caller. The CLI prints a trap diagnostic and exits with status 134. Calls to
this runner from overlapping threads raise `RuntimeError` because wasmtime-py 51 shares
its pending callback exception across threads. A callback may run another guest on the
same thread. Use separate processes for parallel execution.

`fuel` bounds Wasm execution in engine-defined units. It excludes host callback time and
compilation. `memory_limit` caps each guest linear memory in bytes. A cap below the initial
memory size fails instantiation, and growth beyond the cap returns the Wasm `memory.grow`
failure value. The limit excludes engine code, tables and host allocations.

`Runner(max_wasm_stack=2 * 1024 * 1024)` configures the engine's native stack budget
for guest execution. The default is Wasmtime 51's 512 KiB. Deep recursive programs
can hit a Wasmtime stack-overflow trap before reaching Python's `RecursionError`.
Only raise the budget when every calling thread has that much native stack available
on entry, plus headroom for host callbacks, Python frames and the engine. The runner
never resizes the OS thread stack. The pinned Python binding supports up to 2 MiB.
On Linux x86-64, the directly emitted `json_depth` fixture matched its Python recording
at 1 MiB and 2 MiB with over 7 MiB of native stack available on entry. The fixture
covers a 2,000-container round trip and catching `RecursionError` on deeper inputs.

## What differs from a native build

- **The collector needs help to find references.** It scans the stack conservatively,
  but WebAssembly keeps values in locals and on the operand stack, where no scan reaches.
  Around each call that may reach the collector, `spill_roots.py`'s rewrite reserves a frame
  on the linear-memory stack. The frame holds the `i32` and `i64` locals live after the call,
  and such values beneath its arguments. Typed IR's
  [`keep`](../docs/typed-ir.md#binding-lifetime) reaches the command as a `local.get` its
  inline assembly drops (`wasm32_ir.py`), so its local stays live until there. A callee
  that collects only on its way to an
  exception or exit, as `pys_fail` does, needs only what a catch reads. The pass rewrites
  each LLVM/WASI command and `runtime.wasm`. The direct emitter gives its programs the same
  frames from typed IR liveness, leaving out `int`, `bool` and `float` values, and a word's
  address, a promise or a cast whose base is kept too or is a parameter: the collector moves
  nothing and finds an object from any pointer into it. It counts a runtime call as
  collecting and returning unless `tir_wasm.py`'s `RETURNS_UNCOLLECTED` names it.
  `check_no_collect.py` checks that list against the code of each `runtime.wasm` the build
  links. The reactor registers the program's global pointer slots.
  The collector scans the stack up to `__stack_high`. `runtime.c` collects only in a module
  the pass rewrote and, under the reactor, only when the program's start function reports
  its roots: `WASM_GUEST_ROOTS=0` emits a program without them, which runs without collection.
  The shared heap tracer scans complete four-byte pointer words on wasm32. Freed memory is
  reused, never returned: linear memory cannot shrink. The engine caps it (4 GiB for wasm32),
  and a host's `memoryLimit` can cap it lower.
- **LLVM/WASI commands use WebAssembly exception handling.** The adapter lowers native
  landing pads to Wasm catches for Pystachy's exception payload. A catch unwinds to the
  handler of the enclosing `try`, as clang's nested catches do: LLVM counts the handler's
  code as part of its catch. Python handlers, cleanup and uncaught reporting use the shared
  runtime. WASI errno numbers can differ from Linux,
  including which subclass a numeric `OSError` constructs. For example, both Wasm routes
  report missing files with WASI errno 44, while Linux reports errno 2.
- **Tracebacks come from the engine's stack.** Wasm code has no return addresses or DWARF to
  read. When a new exception is first raised, the runtime asks its host to keep the stack
  (`pystachy.trace`); its report asks for the program's frames (`pystachy.frames`), each as the
  module offset of its call. The emitter's `pystachy.lines` section maps those offsets to each
  frame's file, line and function. Keeping the stack costs each raise of a new exception
  about 2 µs, plus about 0.08 µs a frame: 100,000 raises caught twelve frames deep took
  0.55 s instead of 0.18 s (natively 0.12 s; CPython 0.15 s). `WASM_LINES=0` omits the section
  and that cost. The Node host gives directly emitted programs CPython's traceback; a code mode
  snippet has no file, so its frames show no source lines. The Wasmtime host, whose Python API
  gives a host function no stack, keeps a trap's instead: each new exception's raise throws an
  exception tag that nothing catches in a small module of its own. Wasmtime reports that as a
  trap whose backtrace also holds the guest's frames, and it raises no signal, so a host that
  enables `faulthandler` later is safe. It costs a raise 1 unit of fuel and about 17 µs five
  frames deep, 21 µs 500 frames deep (100,000 raises caught took 2.2 s instead of 0.6 s).
  `Runner(tracebacks=False)` or `--no-tracebacks` turns it off. Wasmtime keeps a backtrace's innermost 20 frames, the runtime's included, so
  about a dozen program frames fit; a deeper stack's report is the last line alone. The host
  grants no directory, so frames show no source lines.
  LLVM-built commands, whose code has no such table, print the last line alone.
- **No processes, signals, users or dynamic loading.** `wasi_stubs.c` defines those calls to
  fail with `ENOSYS`, so the runtime raises the matching `OSError`.
- **Filesystem access depends on the runner.** The CLI preopens `/` and passes Node's working
  directory as `PWD`. The embedded code mode host supplies no directory mounts.
- **The C library's stdio is musl's.** Its `fwrite` of zero bytes still switches a stream that
  was reading to writing. That drops the read-ahead without moving the descriptor back, and
  marks a read-only stream failed. The runtime skips such writes, which glibc ignores.
- **Pointers are 4 bytes.** Compiled code addresses the runtime's structs through their LLVM
  types, which follow the target's layout. Constants that hold an address in a 64-bit slot are
  rewritten as the address and a zero word (`wasm32_ir.py`). Dynamic class dispatch and
  reflection read the name, class id and flags at their target-specific offsets in `DynType`
  and the flags in a class reflection record. Lowering's types for the runtime's records and
  the direct emitter's offsets come from one table (`RTRECORDS`, [internals](../docs/internals.md)).
  A boxed class record pointer occupies an eight-byte payload slot on both targets.
  `vars()` reads an object's reference fields at the target's pointer width beside its 8-byte
  ints and floats. A frame keeps its locals above its frame address on wasm32, `@main`'s too,
  so the runtime finds a `*args` tuple that a caller made anywhere on the linear-memory stack
  above the callee and copies it before the callee keeps it.
- **The math library is musl's.** Some results differ from glibc's in the last place: musl's
  `cbrt(27)` is exactly 3.0. Two musl results would also be wrong for Python, so the runtime
  corrects them: `float("-nan")` keeps its sign, and `math.fma` keeps the sign of a product
  that rounds to zero when the addend is zero (`wasi_stubs.c`).

## Checking the whole corpus

`known_differences.txt` lists each corpus program whose output in the Wasm modes differs
from CPython's recording, with its reason: one of the differences above, or the pull request
that fixes it. `check_corpus.py` runs `tests/run.sh` in both modes and fails on any other
difference, so a new one is a regression or needs a reason. It also fails when the direct
emitter refuses a program in `wasm-tir` mode, which `WASM_TIR_LOG` records: the LLVM build
that replaces it can match CPython, but code mode has no LLVM. It names entries that now match;
remove them once their fix lands. The whole corpus takes about 15 minutes on four cores;
the [Wasm corpus workflow](../.github/workflows/wasm-corpus.yml) runs it daily in six shards.

For `--log`, select the same programs and modes as the original run. Each program contributes
one result per mode and each `syntax_*` program adds one compiler check. The checker exits 2 for a lost
worker, a malformed failure line, inconsistent counts or an incomplete report. Unexpected
differences and emitter refusals exit 1. With `wasm-tir`, supply `--routes` with exactly one
`emitted` or `refused` record per program, in any order. Only the known `platform_tests`
rejection for `missing_platform_module` occurs before the emitter and needs no route.

```sh
python3 wasm/check_corpus.py                       # every program, both modes
python3 wasm/check_corpus.py --shard 0/6           # the first of tools/shard_cases.sh's six
python3 wasm/check_corpus.py --modes wasm tests/programs/io/*.py
python3 wasm/check_corpus.py --log report.txt --routes routes.txt  # a run's report and WASM_TIR_LOG
```

## Files

| File | Purpose |
|---|---|
| `build.sh` | Runtime, `runtime.wasm`, emitter and program builds |
| `check_corpus.py`, `known_differences.txt` | The corpus in the Wasm modes against its known, explained differences |
| `run.mjs`, `run_wasmtime.py` | Node and Python/Wasmtime runners for commands and direct modules |
| `codemode.mjs`, `tools.mjs` | String-source host and synchronous tool imports |
| `web.mjs`, `web_worker.mjs`, `wasi.mjs`, `link.mjs`, `bundle.mjs` | Code mode without Node: the host, on the calling thread or on worker threads, WASI in memory, the linking `run.mjs` shares, and `lib/`'s bundle |
| `package.mjs`, `package/` | The deployable code mode package: its builder, entry point (`createCodeMode`) and README |
| `../tools/wasm_from_source.py` | Source to Wasm from finalized compiler records |
| `tir_wasm.py` | Typed IR module text to a WebAssembly module, without LLVM |
| `reactor.c` | `runtime.wasm`'s entry: arguments, `pys_init`, the program's code, `pys_finish` |
| `wasm32_ir.py` | Adapts constants, command entry, exception landing pads and libc calls to wasm32 |
| `spill_roots.py`, `check_no_collect.py` | Store references held in the locals of a linked command or `runtime.wasm` where the collector's stack scan finds them; check the runtime calls the direct emitter's frames skip |
| `command_eh.c` | Transfers exception payloads to LLVM/WASI command handlers and resumes uncaught reporting |
| `wasi_stubs.c` | Missing POSIX functions, unwinder stubs, working directory, the memory cap's `sbrk` |
| `include/` | Headers that `wasi-libc` lacks (`dlfcn.h`, `pthread.h`, `pwd.h`, `sys/wait.h`) and declarations `runtime.c` needs (`pystachy_wasi.h`) |
