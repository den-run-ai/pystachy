# Pystachy code mode

Compile short Python programs to WebAssembly and run them with host tools, in Node 22 or later
or a browser. The package holds everything it needs: the
[Pystachy](https://github.com/den-run-ai/pystachy) source compiler and runtime as WebAssembly,
and Pystachy's library as `lib.bundle`. Nothing is installed or downloaded at run time, and no
native compiler or LLVM is used.

```sh
npm install pystachy
```

Prereleases publish under their stage's dist-tag, such as `npm install pystachy@alpha`.

```js
import { createCodeMode } from "pystachy";

const codeMode = createCodeMode();
const tools = new Map([["issues", async (project) => "closed\nopen\nopen"]]);
const result = await codeMode.execute(`
from codemode import call
states = call("issues", "pystachy").split("\\n")
print("open", states.count("open"))
`, { tools, executionTimeoutMs: 5000, memoryLimit: 256 << 20 });
console.log(result); // { status: 0, stdout: "open 2\n", stderr: "" }
codeMode.close();
```

`codemode.call(name, payload) -> str` calls one of `tools`, which takes and returns a string.
`execute` resolves to the exit status and the program's output. A program that does not
compile resolves too, with the compiler's diagnostics in `stderr` and a nonzero status, so an
agent can correct its code and try again.

Pystachy compiles typed code, and snippets often hold values no one type describes: a dict
with mixed values, a JSON document read without checks, a `Counter()` with no item type. A
snippet that the compiler rejects is therefore compiled again with
[dynamic `Any`](https://github.com/den-run-ai/pystachy/blob/main/docs/dynamic-any.md#falling-back-to-dynamic-any),
and then with its `json.loads()` results as `Any` values. A snippet that compiles as typed
code compiles exactly as before. A snippet that was retried has `warnings` in its result: one
line for each retry, with the error behind it. When no retry compiles the snippet either,
`stderr` holds the last error alone and `warnings` the retries.
`createCodeMode({ dynamicAnyFallback: false })` reports the first error instead. A
`PYSTACHY_DYNAMIC_ANY_FALLBACK` in `compilerEnv` takes precedence over that option either way
(`"1"` falls back; any other value does not).

`warnings` holds the compiler's warnings, one per line, and is absent when there are none. The
compiler also checks the code it generates, and what that check finds there fails the
compilation with `pystachy: error: internal check failed in ...`, a compiler bug to report. With
`compilerEnv: { PYSTACHY_IRCHECK: "warn" }` it is the warning
`pystachy: warning: internal check failed in ...` instead: the program still runs, but may
misbehave. `compileWithWarnings(source)` resolves to
`{ module, warnings }`; `compile` and `codeMode` resolve to the module and the exit status
alone. When a compilation fails they reject with an error whose `message` is the compiler's
error, whose `code` is its exit status and whose `warnings` are the lines before the error.

Programs run on worker threads where shared memory allows: always in Node, and in a
browser on a cross-origin isolated page (`Cross-Origin-Opener-Policy: same-origin` and
`Cross-Origin-Embedder-Policy: require-corp`). There a tool may return a promise, a run can have
a deadline (`executionTimeoutMs`), and the page keeps running. Elsewhere programs run on the
calling thread, and tools must return strings synchronously. `createCodeMode({ workers })` takes
`"auto"` (the default), `true` or `false`.

The first call loads the compiler and runtime, starts a worker and has the JavaScript engine
compile their code: 120–260 ms in Node, against 7–20 ms for later calls.
`await codeMode.warm()` does that work ahead of time, for instance while a server starts, by
compiling and running a small program. `warm(n)` readies `n` workers for `n` calls at once.
Imports still cost compile time on every call: `import json` adds about 50 ms.

Each compile's memory is capped at 256 MiB, or `createCodeMode({ compileMemoryLimit })` bytes:
past it the compile resolves with status 1 and an error in `stderr` that says the compiler ran
out of memory and names that option, and later calls are unaffected. A program that outgrows
its own `memoryLimit` ends with `MemoryError` alone. A compile that imports `json` takes about
30 MiB, and one that imports `logging` about 160 MiB; long list and dict literals take far more
than the same data read with `json.loads()`. The compiler also checks the typed code it builds,
which takes memory of its own on a long function
([#2275](https://github.com/den-run-ai/pystachy/issues/2275)):
`createCodeMode({ compilerEnv: { PYSTACHY_IRCHECK: "0" } })` turns the check off.

A run's deadline starts with the program: it does not cover the compile, and no option times
a compile. Pystachy's tests hold the compiler's work to grow no faster than the program for
the shapes of program they generate, among them functions nested in one another
([#2267](https://github.com/den-run-ai/pystachy/issues/2267)), but they bound no one
program's compile: a host that needs a deadline for a whole call runs code mode in a process
that it can end.

A compiled program can be too large for the JavaScript engine, which compiles no function of
more than 7,654,321 bytes of code: a very long list or dict literal is the usual cause. `execute`
then resolves with status 1 and an error in `stderr` that says so, and later calls are
unaffected. Load such data with `json.loads()` from a string, or pass it in through a tool or
the `files` map.

Each run starts with fresh memory, an empty environment and no files except the `files` map it
is given: a `Map` of absolute paths to `Uint8Array`s, each a file's bytes
(`new TextEncoder().encode(text)` for text). Another array of single bytes reads the same: a
`Buffer`, a `Uint8ClampedArray`, an `Int8Array` or a `Uint8Array` from another realm, such as
an iframe's. The program reads them and may change them, and the map holds its changes when the
run ends. A value of another type, such as a string or a `Uint16Array`, rejects the call with a
`TypeError` that names its path. Serve `.wasm` files as `application/wasm` so
browsers compile them while they download. `SHA256SUMS` lists each file's checksum.

Pystachy compiles a typed subset of Python: see its
[language guide](https://github.com/den-run-ai/pystachy/blob/main/docs/language.md). Opt-in
comments such as `# pystachy: python-int` (integers past 64 bits) and
`# pystachy: dynamic-any` (values typed `Any`) go at the top of a snippet.
