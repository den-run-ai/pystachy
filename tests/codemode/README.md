# Code mode acceptance benchmark

Thirty short programs as an agent writes them for [code mode](../../wasm/README.md#deploying-code-mode):
each calls host tools with `from codemode import call`, reads the answer as JSON, CSV or
lines, and prints a result. None carries a Pystachy comment or an annotation written for
the compiler. The benchmark counts the snippets that the code mode package compiles and
runs **unchanged** with CPython's output.

| Files | Contents |
| --- | --- |
| `snippets/NAME.py`, `NAME.out` | A snippet, and what CPython prints for it |
| `fixtures.json` | Each tool's answers by payload (`"*"`: any other payload) |
| `codemode.py` | CPython's stand-in for `lib/codemode.py`, answering from the fixtures |
| `record.sh` | Records every `NAME.out` with CPython; `--check` compares instead |
| `run.mjs` | Runs the snippets through a built package and compares |
| `rejected.txt` | The snippets code mode does not compile yet, each with its cause |

## Result

| Snippets | Compile and match CPython |
| --- | --- |
| Unchanged, as `createCodeMode()` compiles them | 29 of 30 |
| Unchanged, with `dynamicAnyFallback: false` | 15 of 30 |

Measured with `run.mjs` on the package that `wasm/build.sh` and `wasm/package.mjs` build
from this tree, so by the compiler and runtime as Wasm, with Node 22 on Linux x86-64. A
snippet that the compiler rejects as typed code compiles again with
[dynamic `Any`](../../docs/dynamic-any.md#falling-back-to-dynamic-any), then with its
`json.loads()` results as `Any` values: 15 of the 29 compile at once, one after one retry
and 13 after two. No snippet runs and prints something else: the one that does not match
is a compile error, named in `rejected.txt`. The compiler's
[check of its own IR](../../docs/typed-ir.md#validation) warns in no snippet. Such a warning
is a compiler bug, whatever the snippet printed: `run.mjs` names the snippets and fails.

## Running it

`wasm/test_package.mjs` runs the benchmark on the package it builds, in CI's Wasm step,
which it lengthens by about ten seconds. It fails where a snippet outside `rejected.txt`
stops matching, where a listed snippet starts to, where any snippet runs and prints other
output, and where the compiler's check warned in one. By hand, from the repository root:

```sh
wasm/build.sh runtime-wasm && wasm/build.sh compiler-wasm
node wasm/package.mjs build/wasm/package
node tests/codemode/run.mjs build/wasm/package
node tests/codemode/run.mjs build/wasm/package --no-fallback
node tests/codemode/run.mjs build/wasm/package --prefix '# pystachy: dynamic-any'
```

## Changing it

Add `snippets/NAME.py` as the agent wrote it, add tool answers to `fixtures.json`, and
record with the CPython of `.python-version`: `PYTHON=python3.13 tests/codemode/record.sh`.
Never copy Pystachy's output into a `.out`. A snippet must be deterministic: no clock,
randomness or environment. Where code mode rejects a new snippet, name it in
`rejected.txt` with the cause; remove a line when its snippet compiles.
