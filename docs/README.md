# Documentation

Pystachy compiles a typed subset of Python to native code. Start with a small
program you can also run under CPython, then check the APIs your application uses.

## Start here

1. [Install Pystachy](install.md): pip or uv, native archives, Docker or a source build.
2. [Run your first program](getting-started.md): compare CPython, JIT and AOT;
   read a real diagnostic, fix the program and measure it fairly.
3. [Check supported Python](language.md#support-at-a-glance) and
   [library support](stdlib.md#library-support-at-a-glance).
   Import success alone does not establish that a package works.

## Use Pystachy

| I want to… | Read |
|---|---|
| Understand types, inference or a rejected program | [Language](language.md), [typing](language/typing.md), [compatibility limits](language/compatibility.md) |
| Choose an appropriate workload | [Costs by feature](language.md#performance-and-complexity), [representation costs](performance.md#representation-costs), [application examples](../examples/) |
| Use a library or adapt a Python package | [Library support](stdlib.md#library-support-at-a-glance), [module guide](../lib/README.md#module-guide), [porting and upstream tests](porting.md), [third-party ports](../ports/README.md) |
| Read or write JSON | [Native JSON](json.md): API, recursive values, dynamic storage and limits |
| Repair malformed JSON | [Python API and standalone CLI](../ports/json_repair/PORT.md), [native companion for CPython](packages.md#install-native-json-repair-into-cpython) |
| Use mixed values or large integers | [Dynamic `Any`](dynamic-any.md), [promoting integers](python-int.md), [explicit `mpz`](mpz.md); these remain experimental |
| Call C or Python, or build a Python extension | [Interoperability](ffi.md), including ABI and ownership contracts |
| Handle I/O readiness or weak references | [POSIX select](select.md), [weak references](weakref.md) |
| Package a library or deploy an application | [Packages and deployment](packages.md), [package tutorial](../examples/package/README.md) |
| Run work in parallel | [Concurrency](concurrency.md) |
| Compile to WebAssembly, or run snippets with host tools in Node or a browser | [WebAssembly backend](../wasm/README.md), [code mode package](../wasm/package/README.md) |
| Run pytest-style tests natively | [Native pytest runner](pytest-native.md): an experimental, bounded pytest dialect, checked against CPython pytest |

## Measure and improve performance

Start with the [performance guide](performance.md) for compilation, execution,
memory and emitted LLVM. The Linux native CLI reuses compiled programs across
`pystachy run` launches through its [program cache](program-cache.md), so
measure first runs and cache hits separately. Then choose a workload-specific
guide:

| Workload | Guide |
|---|---|
| Text, regex and memoization | [Caching](caching.md), [router example](../examples/route/README.md), [regex matchers generated from a profile](re-specialization.md) |
| JSON and data repair | [JSON benchmarks](json.md#benchmarks), [json_repair](../bench/json_repair/README.md) |
| General Python workloads | [Extended benchmarks](extended-performance.md), [adapted pyperformance](../bench/pyperformance/README.md) |
| Numerical and machine-learning code | [microGPT](../bench/microgpt/README.md), [nanoGPT](../examples/nanogpt/README.md), [arrays](../examples/ndarray/README.md) |
| Integer representation | [Integer benchmarks](../bench/integers/README.md) |

Measurements describe the source revision and inputs recorded with them.
Historical evidence is linked to that revision; rerun a benchmark before treating
its numbers as results for your build.

## Develop the compiler

| Task | Guide |
|---|---|
| Make a first contribution | [Contributing](../CONTRIBUTING.md), [agent workflow](../AGENTS.md) |
| Follow a program through compilation | [Compiler internals](internals.md#compilation-pipeline), [source map](../src/README.md) |
| Understand or change optimization | [Typed IR](typed-ir.md), [reduced LLVM optimization checks](llvm-validation.md) |
| Inspect compiler stages or a diagnostic | [Compiler inspection](compiler-inspection.md): hosted prototype, pass diffs and structured diagnostics |
| Work on runtime code or its ABI | [Runtime in the subset](runtime-in-subset.md) |
| Opt a library module in to dynamic `Any` | [Admission rule](dynamic-any.md#admission-and-containment), [library boundary inventory](dynamic-any-boundaries.md) |
| Choose a check or investigation tool | [Development tools](../tools/README.md), [testing and CI](testing.md) |
| Write an issue, pull request, guide or release notes | [Writing guide](writing.md), [submission format](../CONTRIBUTING.md#issues-and-pull-requests) |
| Support a compatibility, port or performance claim | [Evidence guide](evidence.md) |
| Build a small LLVM for Pystachy | [Minimal LLVM toolchain](llvm-toolchain.md): six tools, one target, glibc 2.28 |
| Prepare a release | [Release procedure and stages](releasing.md), [published releases](https://github.com/den-run-ai/pystachy/releases) |

Keep these guides focused on current behavior. Superseded designs, dated audit
dumps and chronological development logs remain in Git history and their PRs.
