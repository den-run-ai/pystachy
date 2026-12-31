# Testing and verification

Supported programs are checked against CPython in both JIT and AOT modes. The suite also
checks rejected programs, documented deviations, the self-hosting fixed point and runtime
contracts. Use the CPython version in `.python-version` and install the development tools
with `python3 -m pip install -r tools/requirements-dev.txt`.

For user-authored pytest-style tests, the experimental [native pytest runner](pytest-native.md)
collects a bounded source subset, generates typed calls and fixtures, and compares
native phase outcomes with the original files under CPython pytest. Run its
hosted/native parity and failure controls with `make test-pytest-native`.
`make test-pytest-workloads` applies shared pytest assertions to maintained
application and pyperformance APIs, comparing each independent suite with
CPython pytest in JIT and AOT modes.

## Commands

Run these from the repository root:

| Command | Purpose |
|---|---|
| `make` | Bootstrap the native compiler; successive compilers must emit byte-identical IR for the compiler and subset runtime. |
| `make test` | Run the differential, rejection and deviation suite with the native compiler, JIT and AOT. |
| `make test-py` | Run the same suite with the compiler hosted by CPython. |
| `make coverage` | Measure which statements and branches of the compiler's source that suite, the FFI and runtime-cache suites, the IR checks and the compiler's unit tests run, in the CPython-hosted compiler ([compiler coverage](#compiler-coverage)). |
| `make runtime-coverage` | Measure which lines and branches of the runtime's C code the corpus's programs and the FFI suite run ([native runtime coverage](#native-runtime-coverage)). |
| `make variants` | Run the suite, JIT and AOT, in configurations that verification does not test: combinations of IR passes turned off, and the runtime and AOT programs built at `-O0` ([configuration variants](#configuration-variants)). |
| `make verify` | Run the complete verification plan and write `build/verification.json`. |
| `make check-fast` | Run Ruff, mypy and selected hosted compiler unit tests; no LLVM or native build needed. |
| `make lint-python` | Run Ruff only. |
| `make lint` | Run Ruff, ShellCheck and Clang warnings. |
| `make typecheck` | Run mypy on the Python compiler and its entry point; no native build needed. |
| `make check-recordings` | Check expected outputs, remaining deviations, unchanged upstream sources and test-tree hygiene. |
| `make test-cache` | Check runtime build-cache reuse, invalidation and failed-build handling with both compilers. |
| `make test-program-cache` | Check default native program reuse, source/toolchain invalidation, setting keys, fresh execution, concurrency, eviction and failure recovery. |
| `make test-ffi` | Check C calls, FFI diagnostics, embedded CPython (`pyobj`) and CPython extension modules. |
| `make python-versions PYTHONS="..."` | Check the compiler under other CPython versions: the hosted compiler's IR, a corpus sample it compiles, and the FFI with each interpreter's libpython ([other CPython versions](#other-cpython-versions)). |
| `make check-ir` | Check the typed IR and its LLVM lowering across the compiler corpus. |
| `make check-runtime` | Check runtime declarations, effects and source agreement. |
| `make irsame REF=<commit>` | Compare IR, diagnostics and exit status with a reference compiler for a refactor. |
| `make bench-extended-check` | Check the extended benchmark runner and CPython/JIT/AOT checksums; no timing thresholds. |
| `make bench-pyperformance-check` | Check the pyperformance runner, ported benchmarks' CPython/JIT/AOT output, and shared pytest API assertions; no timing thresholds. |
| `make bench-match-check` | Check literal, tuple and dataclass `match` dispatch against handwritten branches under CPython/JIT/AOT, including mixed and skewed inputs; no timing thresholds. |
| `make test-pytest-workloads` | Run independent example and pyperformance pytest suites in JIT/AOT, with original CPython pytest as the oracle; no skipped or xfailed workload cases. |
| `make example-cli-check` | Check real example command lines against pinned CPython, JIT and AOT, plus JSON repair process cases, a native replay of the JSON repair corpus and the agent's loopback HTTP transport. |
| `make blas-check` | Check the optional `cblas_dgemm` adapter (`examples/ndarray`) against NumPy and nanoGPT's BLAS backend against its scalar one, under CPython, JIT, AOT and GC stress; needs an LP64 `libblas.so.3` and NumPy. `LD_LIBRARY_PATH` selects the provider; CI checks OpenBLAS and the reference BLAS. |

For quick local feedback, activate the environment with the dependencies from
`tools/requirements-dev.txt` and run `make check-fast`. It runs Ruff, the existing
mypy gate, compiler effect-summary tests (`tools/test_function_summaries.py`), and
all typed-IR unit tests (`tools/test_typed*.py`) under the interpreter selected by `PY`. It builds no native
compiler and needs no LLVM tools. This is a hosted subset; use the full verification
plan for bootstrap, JIT/AOT, GC and runtime evidence. `make check-fast lint` also
runs ShellCheck and Clang warnings, sharing the Ruff prerequisite. Ruff also rejects
obsolete `# noqa` suppressions with `RUF100`.

For a focused edit, select the affected cases:

```sh
make test FILES="tests/programs/strings/str_*.py tests/errors/runtime/rtmode_*.py"
make test-py FILES="tests/programs/strings/str_*.py tests/errors/runtime/rtmode_*.py"
tests/run.sh ./pystachy jit tests/programs/library/lib_fnmatch.py
```

`PYSTACHY_JOBS` controls test workers; the default is one per CPU. Full verification retains
all coverage even when CI distributes the work across jobs. `PYSTACHY_CASE_TIMES=FILE` makes
`tests/run.sh` append each case's wall-clock milliseconds to `FILE` as the case finishes
(`MILLISECONDS CASE`, with GNU `date`), so a run that is killed keeps the times of the cases it
finished; [the shards' weights](#continuous-integration) are made from them.

The ordinary corpus makes the IR checker's findings errors (`PYSTACHY_IRCHECK=1`) and therefore exercises uncached JIT.
`make test-program-cache` separately verifies default misses and hits, requiring
zero frontend and LLVM calls on hits. To run selected ordinary corpus cases
through the default cache, use a private `PYSTACHY_CACHE` and the compiler command
`env -u PYSTACHY_IRCHECK -u PYSTACHY_PROGRAM_CACHE /absolute/path/to/pystachy`.

## Differential tests

Each program is `tests/programs/AREA/NAME.py`, with its expected results beside it. An area is a
directory of tests on one subject (`library`, `classes`, `containers`, `exceptions`,
`optimizations`, `upstream` and others), which the first word of a test's name usually names: put
a new test with the tests whose names it shares, or in `language` for statements, scopes and
functions. Names stay unique across areas, because the runner names a case's temporary files by
them. Rejections are `tests/errors/AREA/NAME.py`, in the same areas. The helper packages that
tests import (`mods/`, `loader/`, `emods/` and others) lie directly in `tests/`, which an importing
test's `NAME.path` names. [`tests/corpus.sh`](../tests/corpus.sh) holds these patterns for every
script that lists the cases. A program or rejection left directly in `tests/` or `tests/errors/`
fails `make check-recordings` and a whole-corpus `tests/run.sh` instead of being skipped.

`tests/run.sh` compares these results for each program `NAME.py`:

| Artifact | Contract |
|---|---|
| `NAME.out` | Exact stdout followed by `[exit N]`, recorded from CPython. |
| `NAME.err`, when present | The final stderr line must match CPython's. Without this file, stderr must be empty. |
| `NAME.in`, when present | Input supplied to the program. |
| `NAME.path`, when present | Module path: `PYTHONPATH` for the recording, `PYSTACHY_PATH` for the compiled test. |
| `NAME.full`, when present | Send stdout to `/dev/full` to check failed writes. |
| `NAME` ending in `_closed_stdin`, `_closed_stdout` or `_closed_stderr` | Start the program with that descriptor closed; CPython's `sys.stdin`, `sys.stdout` or `sys.stderr` is then `None`. |

An AOT build's diagnostics are kept separate from the program's stderr and must be empty.
The runner sets `PYSTACHY_IRCHECK=1` unless explicitly overridden, so that what the IR check finds fails the case instead of warning.

Rejections `tests/errors/AREA/*.py` must fail with status 1 and one source diagnostic on stderr:
`FILE:LINE: error: MESSAGE`, containing the expected message from the source's first line. A
`NAME.path` beside a rejection is its `PYSTACHY_PATH`.
A traceback containing that message does not pass. Syntax cases also exercise the parse-only
`pystachy check` command; runtime-mode cases use `pystachy rt`.

`tests/deviations/*.py` use hand-written expectations for the
[documented differences](language/compatibility.md#deviations-from-cpython). They are kept apart
from CPython-recorded outputs; a `NAME.in` beside one is its stdin. An executable's traceback, which names the checkout's files, is
removed before the comparison, so an uncaught error's expectation is its last line. The suite
covers language behavior, compiler diagnostics,
library APIs, upstream-derived cases, files, exceptions and collector stress. Exact current
counts come from the files and the verification report, rather than a fixed number in this guide.

### Recording expected output

```sh
tests/record.sh NAME
make check-recordings
```

Record differential expectations with `tests/record.sh`; do not edit `.out` or `.err` by hand.
The recorder uses a clean environment, retaining `PATH` and a test's explicit module path.
It rejects a different CPython minor version and warns about a different patch version.

`make check-recordings` re-records into a temporary directory. It fails when an expectation
changes, when CPython now matches a documented deviation, when an unchanged vendored file
fails its recorded upstream hash, or when orphaned artifacts, patch rejects or core dumps
remain in the tree. A deviation that now matches CPython belongs in the differential suite.

## `make verify`

Full verification checks the bootstrap and suite under CPython-hosted and native compilers,
with optimizations disabled, without Python available, under UBSan, and with a collection at
every program allocation. It also runs the contract checks below.

UBSan uses LLVM's compiler-rt builtins (`--rtlib=compiler-rt`) as well as its sanitizer
runtime. Checked 128-bit multiplication on ARM64 needs a helper that libgcc does not
provide. CI checks the shared-library and object-cache JIT paths, including deliberate
overflow and missing-builtin controls, on both Linux architectures. Native thread
stack-size edge cases are compared with the local CPython oracle rather than an
architecture-specific recording.

| Area | Checks |
|---|---|
| Compiler and IR | Valid typed/LLVM IR, runtime ABI and effects, bounded specialization failures, linear compilation, inherited-AST storage and hierarchy comparison code, JIT dead-code removal and inlining, AOT opt-in code retention. |
| Runtime | CPython comparisons for subset runtime functions; dictionary probes and string-hash caching; list storage, shared-container comparisons, file-buffer accounting and streaming consumers. |
| Libraries and interoperability | Regex differential fuzzing and deterministic matcher budgets; FFI calls, embedded CPython and extension modules; runtime build-cache rules. |
| Benchmarks | CPython-equivalent output plus advisory timings. |

The implementation and exact budgets live in `tests/verify.sh` and its named `tools/` probes.
Useful individual checks include `make re-fuzz`, `make re-probe`, `make re-specialize-check`
(matchers generated for random patterns, against CPython's `re`), `make dynany-fuzz`
(seeded programs on [dynamic `Any`](dynamic-any.md) values against CPython, with identity and
containment invariants, plus 30 strict typed/Any parity cases per program, including evaluation
order and first-error traces. The `contracts` group runs three seeds with 150 random cases each,
using the verified native compiler in JIT and AOT, both normally and with program GC stress at
every allocation. `--aot --gc-stress` selects the same configurations locally; the aggregate gate
requires all four modes, 540 cases including 90 parity cases and zero mismatches. This bounded
check complements the full opt-in corpus sweep, `make dynany-optin`), `make dictprobe`,
`make listprobe`, `make eqprobe`, `make fileprobe`, `make streamprobe`, `make jitprobe` and
`make aotprobe` (the runtime's opt-in code that AOT executables keep, by symbol and in a list
store's `-O2` code, plain or not, the allocations `allocelide` lets `-O2` delete and those it
keeps, with the objects they hold, and the allocation window between collections that
`PYSTACHY_GC_MIN` sets).
`make jitprobe` also checks the [JIT runner](internals.md#the-jit-runner) on small C programs
(`tools/test_lljit.py`: its first-use build, cache and `lli` fallback, constructors, `argv`,
status, libraries, objects, archives, errors and signal dispositions; `PYSTACHY_TEST_LLJIT_LLVMS`
adds toolchains of other LLVM versions), and compares JIT launches with CPython under the runner
and under `lli`: inherited descriptors, the program's and its child's whole descriptor tables,
closed standard streams, inherited SIGINT dispositions (sent once the program waits),
shared/object runtime inputs, `-O0` code generation (the runner's, and `llc`'s objects for
`lli`), embedding, temporary cleanup, failed exec and native program-cache miss/hit and AOT
launches.
They use deterministic operation or allocation limits where possible; shared CI runners do
not gate on benchmark speed.

On Linux, `python3 tools/jit_unwind_stress.py --rounds 16` replays the three programs
from [#1924](https://github.com/den-run-ai/pystachy/issues/1924) under LLJIT, each in 16
fresh processes and 16 more with program GC stress. It disables the program cache,
checks that the JIT runner generated code and compares stdout, exit status and all
non-timing stderr with the CPython recordings. CI runs this after `opt-off-1` on x86-64
and ARM64 with normal optimizations. Code PRs run two rounds after `safety-1` on x86-64.
The log gives failures per program and GC setting and the first mismatch for each.
The simulated unwinder failures in `tools/test_unwind_stop.py` run in Lint on x86-64
and after `opt-off-2` on ARM64.

`make python-int-gate` enforces the reviewed promoting-int compatibility baseline across
`tests/programs/`: a fresh pinned-CPython oracle and both JIT and AOT for each entry module
with `# pystachy: python-int`. Its manifest, `tools/python_int_optin_exceptions.json`, names
one case and mode per accepted limitation, with an exact diagnostic, classification, rationale
and tracking issue. New or changed failures, unexpected passes, failed oracles and missing
checks fail the gate. Remove an exception when its case starts passing; never add one to
hide a crash or a wrong result in supported code. `PYTHON_INT_GATE` passes tool options;
`--shard-index 0 --shard-count 3` selects one CI shard. Reports from `--cases` or a single
execution mode are useful for investigation but cannot satisfy CI's full-sweep requirement.

`make python-int-optin` retains the exploratory sweep and `PYTHON_INT_OPTIN="--compare BASE"`
comparison with an earlier report. It can use `--any-python` for local comparisons on another
patch version, unlike the gate, which requires the pinned interpreter. Exploratory reports
never substitute for gate evidence. `tools/python_int_optin.py --gate` invokes the gate too.

`make dynany-graph` and `make python-int-graph` opt in whole import graphs rather than entry
modules, with [`PYSTACHY_OPT_IN`](dynamic-any.md#opting-in-a-whole-program) and no source edits;
`--graph lib` adds `lib/`. The dynamic `Any` sweep checks exact manifests of compiler
diagnostics (`tools/dynany_graph*_exceptions.json`); a run-time failure always fails it. Both measure a possible default; neither is a
verification stage.

`build/verification.json` records each stage's result, duration and counts, plus the source
revision and hashes, toolchain, platform and timestamp. A suite run passes only when its
`passed`, `failed` and `expected` counts prove every expected case ran. Missing stages or
partial coverage fail verification.

The harness sets the options each stage tests and ignores caller options that could change
coverage, listing them in `ignored_env`. It retains `PYSTACHY_LLVM` and `PYSTACHY_JOBS`.
`tests/verify.sh --list` prints the current plan. `tests/verify.sh GROUP` runs one group locally;
run concurrent groups in separate checkouts because they share `build/verify` and the report path.

## IR identity for refactors

`make irsame REF=<commit>` builds and caches the reference compiler in `build/ref/`, then
compares it with `./pystachy`. `make irsame-py REF=<commit>` compares the hosted compilers.
Use `FILES="..."` to select cases; otherwise the corpus includes the compiler, runtime,
differential tests, deviations, benchmarks and compile-only IR probes.

The oracle compares emitted IR byte for byte, rejection messages and exit statuses.
It normalizes each compiler's own library prefix to `lib/` in diagnostic source locations.
In IR, a string constant whose text is the compiler's real library directory, its home, a
library module's file or the `ImportError` message naming one becomes `<lib>` or `<home>`,
with the constant's sizes recomputed. No compiler emits those placeholders, so a relative
path where the other compiler embeds a real one still differs. Diagnostic text, line
numbers, unrelated paths and other IR remain significant. Each compiler
still reads its own library and runtime inputs. Direct executables and Python script
commands have their homes recognized; unfamiliar wrappers keep raw comparisons.
Messages with quoted library paths or ambiguous quoting also stay raw so normalization
cannot hide a change to diagnostic prose; possessives such as `CPython's` and `f()'s` are
prose, not quotes.
Use it when a refactor should preserve code generation. An intentional optimization can
change IR and needs behavioral tests instead.

## Inference restarts

A restart compiles the whole program again ([bootstrap](internals.md#bootstrap)). The
hosted `python3 tools/inference_restarts.py --record OUT.json [FILE.py ...]` compiles each
file as `pystachy ir` does, `--jobs` at a time (default: `pystachy.py` and
`tests/programs/*/*.py`), and records each restart's cause, what the attempt found and how
long each attempt took. It also records the choices the last attempt compiled with: the join
hints, declined specializations, wanted narrowings, admitted hierarchies and the identity,
class-box, exception-handling and optional-import settings. A single inference pass must
reproduce that state ([#1804](https://github.com/den-run-ai/pystachy/issues/1804)).
A restart that the next attempt took as a round from mark A
([frontend](internals.md#frontend-and-specialization)) is marked `round`; it is still an attempt.
Restarts count attempts, not work: every pass after the first is one, including the pass a join
takes when a module's code or a declaration first reads it, and a round repeats admission,
declarations and discovery but not loading or normalizing. Across a change that turns in-place
replays into rounds, compare passes and the discarded share of compile time, not restart counts alone.
`--summary REC.json` counts restarts by cause, how many of them were such rounds, and the
share of hosted compile time that discarded attempts took. `--compare BASE.json HEAD.json` names the programs whose attempts
or final state differ and exits 1 if any needs more attempts. Record the base in a checkout
of its own commit, as `irsame` builds its own reference compiler. `--oracle OUT.json [FILE.py
...]` compiles each file that restarts once more, in a fresh process and one attempt, from the
facts its last attempt compiled with (`driver.Facts`), and exits 1 unless the IR is the same:
those facts must be all that an attempt depends on.

`make check-ir` verifies typed-IR structure, LLVM acceptance, and the effect summaries,
runtime calls, function attributes, field TBAA tags or calls of compiled functions recorded for
`tests/ir/*.py` (`NAME.fx`, `NAME.calls`, `NAME.attrs`, `NAME.tbaa`, `NAME.inline`). These probes
compile without running.
A probe for an open bug goes in `tests/ir/pending/`, outside the corpus, and runs with
`make check-ir FILES=tests/ir/pending/NAME.py`.

## Syntax errors against CPython

`tools/syntax_sweep.py` compares `pystachy check` with CPython's `compile()` without running
the sources. Give it files, directories or snippet files separated by `----` lines:

```sh
python3 -I tools/syntax_sweep.py --compiler ./pystachy /usr/lib/python3.13
```

It reports diagnostic differences separately from valid Python that Pystachy cannot parse.
Current boundaries are in [syntax checks](language/semantics.md#syntax-errors). Earlier test
counts and syntax-survey results are retained as [historical snapshots](https://github.com/den-run-ai/pystachy/blob/06e3ad5d08514ba31fb231fe4636a962fe6578e3/docs/archive/verification-snapshots.md).

## Older glibc

Verification runs on Ubuntu 24.04 (glibc 2.39). `tools/manylinux_check.sh`, run in the
`manylinux_2_28` image (AlmaLinux 8: glibc 2.28, GCC 8's `libgcc_s`, a C compiler that builds
non-PIE executables by default), bootstraps the compiler with the LLVM of `PYSTACHY_LLVM`, runs
`tools/linux_abi.py --max-glibc 2.28` over the compiler, an AOT program and an extension module
it builds, and runs corpus areas in JIT and AOT:

```sh
docker run --rm -v "$PWD:/src" -w /src -e PYSTACHY_LLVM=/usr/bin \
  quay.io/pypa/manylinux_2_28_x86_64@sha256:d086f64cddcace250ef0f0073583c51b8298159303290a730c9f59bd91edfd2c \
  sh -c 'dnf -y -q install clang llvm && tools/manylinux_check.sh'
```

The default areas leave out four cases whose output differs there for reasons of the system,
not the compiler: `exec_signal` (its `/bin/sh` is bash, whose job message names the line), and
`float_power_rounding`, `lib_statistics` and `upstream_math_testfiles`, whose last digits come
from libm, as CPython's do on the same system. The
[manylinux workflow](../.github/workflows/manylinux.yml) runs the script daily, on demand and
on relevant `main` pushes with AlmaLinux 8's LLVM 22 on x86-64. The script also checks a
handler with both JIT launchers and both code generation levels. To check a different LLVM,
point `PYSTACHY_LLVM` at its bin directory inside the container.

## Compiler coverage

`make coverage` measures which statements and branches of `src/pystachy_compiler/` the
compiler's tests run, with the CPython-hosted compiler under
[coverage.py](https://coverage.readthedocs.io/), pinned in `tools/requirements-dev.txt`. It runs
five suites, each under a coverage.py context of its name:

| Suite | Runs |
|---|---|
| `corpus` | The differential, rejection and deviation suite, JIT and AOT (`tests/run.sh`, as `make test-py` does). |
| `ffi` | `tests/ffi/run.sh`, JIT and AOT: C calls, FFI diagnostics, embedded CPython and extension modules. |
| `cache` | `tests/cache.sh`: the runtime cache's rules and the driver's search for LLVM and for itself. |
| `unit` | The compiler's unit tests, `tools/test_typed*.py` and `tools/test_function_summaries.py`, and those of code that the hosted corpus does not run: the native program cache's (`tools/test_program_cache*.py`, `tools/test_cached_run*.py`, `tools/test_cache_toolchain.py`), `--emit-ir`'s (`tools/test_retained_ir.py`), the C runtime cache's (`tools/test_runtime_c_cache.py`), `tools/test_ctypes_schema.py` and `tools/test_source_lines.py`. |
| `ir` | `tools/check_ir.sh` on the programs the corpus does not compile: `pystachy.py` and `runtime.py`, as the bootstrap's first stage compiles them, the benchmarks and the `tests/ir/` probes with their effect, call, attribute and TBAA contracts. |

`FILES="..."` selects corpus cases and runs the corpus alone; `COVERAGE_SUITES` names the
suites to run. The results go to `build/coverage/`:

| File | Contents |
|---|---|
| `html/index.html` | Each module's source, marked line by line, with the suites that ran each line. |
| `summary.md` | The commit; statement and branch coverage, in all and for each suite alone; what only the other suites run; a table of the modules, with the corpus's own total beside each. |
| `coverage.json` | coverage.py's JSON report. |
| `badge.json` | Statement and branch coverage, as a [shields.io endpoint](https://shields.io/badges/endpoint-badge). |
| `parts/` | Each suite's data (`data.PART`), counts (`PART.json`) and test report (`PART.log`). |

The percentages are **hosted compiler coverage**: the compiler's own source, as CPython runs
it, statements and branches apart. coverage.py's own total, which the summary also gives,
counts both together. None of it measures `runtime.c`, `runtime.py`, `lib/` or the compiled
programs, which run as native code ([native runtime coverage](#native-runtime-coverage)
measures `runtime.c`'s). The native compiler's runs in `make verify` (its own bootstrap stages,
the sanitizer, Python-free and collector-stress stages) add nothing to it either, though they
run the same compiler code. The [native program cache](program-cache.md) (`program_cache.py`,
`cached_run.py`, `cache_toolchain.py`) serves only the native compiler: `pystachy run` under
CPython bypasses it, so only the `unit` suite measures it, and what only a native run reaches
(recording a miss's toolchain inputs, launching a cached program) stays unmeasured.

[`.coveragerc`](../.coveragerc) holds the settings. Each compiler process starts through a
launcher that counts it and writes its own data file. `pystachy run` replaces its process with
`lli` through `os.execv`, so coverage.py saves the data first (`patch = execv`); without that,
JIT runs record nothing. A suite fails unless every process left data, but for the one build
that `tests/cache.sh` kills on purpose. `tests/cache.sh` runs a copy of the compiler in a
directory of its own, which `[paths]` maps to `src/`. Each suite starts with an empty runtime
cache, so the runtime's build is measured too. `make coverage` fails when a test fails or data
is missing, never because of a percentage: there is no threshold.

`COVERAGE_SHARD=I/N` limits the corpus to shard `I` of `N`, as `tests/verify.sh` shards it
(`tools/shard_cases.sh`), and `COVERAGE_REPORT=0` leaves out the report.
`tools/coverage_report.py` combines such parts later. It first checks that every part passed
with complete data, that no suite was measured twice, that no shard is missing and that all
parts measured one commit.

## Native runtime coverage

`make runtime-coverage` measures which lines and branches of the runtime's C code the programs
run: `runtime.c` with the `ryu/` and `mpz/` files it includes, `pyembed.c` (embedded CPython) and `pyext.c`
(the extension-module ABI). It builds a new runtime cache with clang's
[source-based coverage](https://clang.llvm.org/docs/SourceBasedCodeCoverage.html)
(`PYSTACHY_CFLAGS="-fprofile-instr-generate -fcoverage-mapping"`), then runs the corpus's
programs, JIT and AOT, and the FFI suite, AOT, with the native compiler. It needs clang's
profile runtime (Ubuntu's `libclang-rt-18-dev`, which `tools/setup.sh` installs) and LLVM's
`llvm-profdata` and `llvm-cov`. `FILES="..."` selects corpus cases. The results go to
`build/runtime-coverage/`: `html/` (llvm-cov's annotated source, with branch counts),
`summary.md` (lines, branches, functions and regions for each file and for each section of
`runtime.c`: the collector, strings, arithmetic, lists, dicts, sets, I/O, exceptions and the
rest), `coverage.json` (llvm-cov's summary), `lcov.info`, `badge.json` and `parts/`: each part's
(a suite's, or a shard's of the corpus) profile, counts and log. `RUNTIME_COVERAGE_SHARD=I/N` and
`RUNTIME_COVERAGE_REPORT=0` measure one part, as for the compiler's coverage, and
`tools/runtime_coverage.sh --report` combines the parts in `parts/`. It first checks that every
part passed with a profile, that no suite was measured twice, that no shard is missing and that
every part measured the commit whose sources the report's objects are compiled from.

Each instrumented program adds its counts at exit to one profile for each kind of binary (the
JIT tier's shared runtime, AOT executables, extension modules); a program that ends by a signal,
`_exit()` or `os.execv` adds none. The driver compiles a copy of `runtime.c` behind a `#line`
directive, which clang's coverage mapping does not follow, and `pyembed.c` and `pyext.c` from
standard input. llvm-cov therefore reads the counts through objects compiled here from the
sources themselves, with the same flags: clang finds a function's counters by its name and a
hash of its body, and a function whose body differs from its source's (llvm-cov's "mismatched
data") fails the run. `runtime.py`, which Pystachy
compiles, carries no instrumentation and is not measured, nor are the C probes (`make dictprobe`
and the others), which compile `runtime.c` under macros of their own. As for the compiler's
coverage, a failed test fails the run and no percentage does.

The instrumented runtime's machine code differs from the normal build's, and so do the stack
words and registers that the conservative collector scans; the corpus must pass all the same.
Running it so found that `open()` could keep alive the unreachable writer that it collects to
close, where register allocation left that writer in a callee-saved register across the
collection.

## Reading coverage

Coverage shows which code ran, not that it ran correctly. The differential tests, rejection
fixtures and collector stress check results; a covered line can still miss a combination of
types, an optimization pass or an exception path. A missed line is either untested behavior or
code that only runs outside these suites, which the per-suite figures and the report's contexts
help tell apart. Coverage is advisory: no check requires it and no change has to raise it, while a
fix still needs a regression test that fails without it ([contributor guide](../CONTRIBUTING.md#validation)).

What a change adds is reviewed where it is: with `COVERAGE_BASE=REF` (for example
`make coverage COVERAGE_BASE=origin/main`), either summary also lists the code changed since the
merge base of `REF` and `HEAD`, uncommitted changes included, that no suite ran: its statements or
lines not run and its branches not taken. Review those before any threshold on the total. The
Coverage workflow lists them for a manual run on a branch
(its `base` input, `origin/main` by default). A selection (`FILES=...`) runs less of the suites, so
it lists more.

The [Coverage workflow](../.github/workflows/coverage.yml) runs both measurements daily and on
demand, and on pushes to `main` that change its setup or the suites' runners. PRs do not launch
this exhaustive matrix; run it manually on a PR branch when coverage detail is needed.
The compiler's coverage runs in 28 parallel jobs (the corpus in 24 shards, and the FFI,
IR, runtime-cache and unit suites in one each) and the runtime's in ten
(the corpus in nine shards and the FFI suite), following one verified compiler producer; a report job
for each combines its parts. As for CI's groups, each job targets under ten minutes of work
within a 15-minute limit. A hosted shard's work varies about 1.7 times with the runner: at ten
shards, one to three of them reached the limit in most runs, and at sixteen, one to four in runs
52893778857 and 52918030876, whose sixteen shards took 10,851 and at least 12,004 s in all, so the
corpus has 24. Six runtime shards took 578 to 911 s, one cut at the limit, so it has nine. Each corpus
part keeps its cases' times as `corpus-N.times` in its artifact, written as each case finishes, so
a shard that runs out of time still shows where its time went.
Job summaries show the summaries, and the reports are workflow
artifacts. After each run on `main`, a separate job, which runs no
tests, commits the summaries and badges of the reports that passed to the `badges` branch, which
the README's badges read:
[`coverage.md`](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md) and
`coverage.json`,
[`runtime-coverage.md`](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)
and `runtime-coverage.json`.

## Configuration variants

`make variants` (`tools/variants.sh`) runs the differential, rejection and deviation suite, JIT
and AOT, in configurations that `make verify` does not test and that must change no result:

| Variant | Configuration |
|---|---|
| `opt-1` … `opt-6` | `PYSTACHY_OPT` turning off the IR passes that each row of a covering array of their pairs leaves off. Verification runs every pass on and all of them off (`-all`); with these six rows, every two passes run in each of their four on/off combinations. A pass added to `OPTS` gets a column of its own; the rows have room for fifteen passes (`tools/variants.sh`). |
| `cflags-O0` | `PYSTACHY_CFLAGS=-O0`: the runtime unoptimized, and with it an AOT program's whole module, whose IR then runs as the compiler emitted it. The runtime's frames keep every local in memory, which changes the dead words that the conservative collector scans as roots. Its JIT runs in `lli` (`PYSTACHY_JIT_LAUNCHER=lli`), the fallback of the [JIT runner](internals.md#the-jit-runner) that verification and the other variants use. |

`make runtime-coverage` is another variant: clang's instrumentation changes the runtime's register
allocation, and only that build showed `open()` keeping alive the writer it collected to close
(`tests/programs/runtime/rt_list_vacated.py`). With the fix reverted, the runtime built at `-O0`, `-O1`, `-O3`,
`-Os` or `-Oz`, or with LLVM's basic or PBQP register allocator, still passes.

`VARIANTS="opt-1 cflags-O0"` selects variants, `FILES=...` cases, `VARIANTS_SHARD=I/N` a shard of
the corpus (`tools/shard_cases.sh`) and `MODES=jit` one tier. The script drops the caller's
settings that verification drops, builds each variant's runtime in a cache of its own and writes
the logs to `build/variants/`, so run one at a time in a checkout. It builds the selected variants'
runtimes (JIT, and AOT where `MODES` has it) first, `PYSTACHY_JOBS` at once, since each is one
process at a time that the variant's workers would wait for. Each variant takes about as
long as `make test`. The [Variants workflow](../.github/workflows/variants.yml) runs each one in
four shards (24 consumer jobs plus one compiler producer) daily, on demand and on relevant `main` pushes. The lighter `opt-1`
and `cflags-O0` rows share one build per shard; the slower optimizer rows run separately
within the 15-minute job limit. PRs run the seven
configurations on representative and changed cases in **two workers**, reusing the verified
bootstrap. Each worker runs three or four configurations with private runtime caches and records its
exact cases and results. The PR aggregate requires both workers to pass.

Each full Variants artifact includes `worker.json` with that consumer's CPU, source commit,
toolchain, shard, configurations and outcome. Use these identities with the workflow's job
execution times when comparing headroom; a producer's CPU does not identify its consumers.

Variants and native runtime coverage each build the default compiler once per workflow run.
Consumers validate the source/commit, LLVM and Python versions, Linux ABI, run identity and
payload checksums with `tools/verification_bootstrap.py` before execution. Runtime caches
stay private: variants still build every selected runtime configuration, and coverage still
builds each instrumented runtime. Hosted compiler coverage remains independent. No compiled
binary or successful test/proof result is reused between runs.

## Other CPython versions

The tests' expected output is what the CPython of `.python-version` prints, and verification
runs under that interpreter. The compiler itself runs under CPython 3.11 or later; compiled
programs embed CPython, and CPython imports extension modules, from 3.12.
`make python-versions PYTHONS="python3.11 python3.15t"` (`tools/python_versions.sh`) checks
each interpreter in these ways:

| Check | Requirement |
|---|---|
| IR | Run by that interpreter, the hosted compiler emits the IR of stage 1 of `make` for itself and for `runtime.py`, byte for byte. |
| Corpus sample | `tests/programs/syntax` and `tests/programs/imports` pass in JIT and AOT with that hosted compiler; `FILES` selects other cases. |
| FFI | `tests/ffi/run.sh` passes with the interpreter's libpython. It may skip only what that interpreter cannot run: embedding and extension modules before 3.12, extension modules on a free-threaded build before 3.15, and the JSON repair replay, whose oracle is the pinned CPython. |
| GIL | On a free-threaded build from 3.15, an `abi3t` module's import fails under `PYTHON_GIL=0` and `-X gil=0`. |

The [Python versions workflow](../.github/workflows/python-versions.yml) runs these checks with
CPython 3.11, 3.12, 3.14 and 3.15 and the free-threaded 3.14t and 3.15t: daily, on demand and
on relevant `main` pushes. Like Variants, it builds one verified bootstrap and each interpreter's
job restores it. Each job also installs the compiler with pip and uv under its interpreter
(`tools/compiler_install_smoke.py`), which the Installation workflow runs with the pinned one. Pull requests do not run it, because their [job budget](#pr-budget) is full.
Its interpreters are pinned to exact releases, like `.python-version`, and are updated by hand.

Compiled programs keep the semantics of the pinned CPython whichever interpreter hosts the
compiler. Other minor versions print differently for some corpus programs (CPython 3.12.16 for
116 of 2,964), so `tests/record.sh` refuses them.

## Continuous integration

The [CI workflow](../.github/workflows/ci.yml) runs on pull requests (including forks), pushes
to `main` and manual dispatch. Pull requests test the branch merged with the then-current
`main`. A newer PR push cancels its previous run; commits on `main` run to completion.
Markdown/docs-only PRs run Lint and submission format checks plus a lightweight
`Verification` check. The legacy DCO job always skips, preserving its required check name.
The x86-64 bootstrap worker classifies the tested merge commit's
changes against its base. The documentation plan skips toolchain setup, builds and
verification/variant workers. On a code PR the qualification job runs one row, the Lean
ratchet on the PR's sample; the documentation plan skips it.
Renaming a source file into `docs/` still selects code verification.
Classification verifies the immutable event merge SHA and its PR-head parent. If
GitHub generated that merge against a newer base than the event payload records,
CI requires code verification and uses the validated merge's first parent for changed-case
selection. A wrong checkout, wrong PR head or non-merge commit fails classification.
Other PRs use the compact profile below. Pushes to `main` and manual CI runs retain
complete verification for the release gate.
The toolchain is Ubuntu 24.04, LLVM 18 and the CPython version pinned in `.python-version`.

The top-level `bench/*.py` step requires successful CPython, JIT and AOT runs with
identical stdout and stderr. AOT builds must succeed silently and produce a fresh
executable. The aggregate independently requires every benchmark in the checkout
exactly once, matching program/parity counts and finite positive timings for all four
phases; these are evidence checks, with no speed threshold.

The `benchmarks` group (on a PR, the qualification job's row) also runs
`make bench-pyperformance-check` with that run's verified native compiler. Every delivered adaptation must match CPython stdout in JIT and AOT on
bounded smoke inputs; a mismatch or failed build fails the group and aggregate gate.
It also runs the shared pytest API assertions for all 38 delivered workloads.
The row's artifact includes `pyperformance-smoke.json` and `pytest-pyperformance.json`. This is correctness coverage,
with no timing thresholds or claim to run the upstream pyperf harness.

The same group runs `make bench-match-check`: six workload/distribution combinations
validate literal, tuple and dataclass patterns against equivalent handwritten branches
under CPython, JIT and AOT. The controller rejects mismatched checksums, work counts and
unexpected output. Its `match-dispatch-smoke.json` artifact is correctness evidence;
paired performance and optional pyperf measurements have separate reproduction commands
in [the match benchmark](../bench/match_dispatch/README.md).

A code PR's qualification row and full runs' `gc-aot-0` jobs run 20 independent example API suites through
`make test-pytest-workloads PYTEST_WORKLOAD_ARGS='--group examples'`, reusing the
verified compiler. Splitting these checks between existing jobs leaves more room
within the 15-minute budget without adding workers. `pytest-workloads.json` records every
original-pytest comparison. The Make targets use `PYTEST_WORKLOAD_JOBS=4`; the suite
runner also accepts `--jobs 1` for a serial replay. Each worker uses one compiler process
and a private runtime cache. Results retain the selected suite/mode order, failures keep
the complete inventory, and cancellation terminates only this invocation's process groups.
Missing modules/results, empty suites, skips, xfails and failed builds fail this
check. These tests supplement the exact CLI, FFI, upstream-reference and timing
contracts below; they do not replace those distinct observations.

A code PR's qualification row (full runs' x86-64 `hosted-1`) also runs `make test-pytest-native` with the verified compiler
and pinned original pytest oracle. Its JIT examples retain the hosted compiler; repeated
native builds use `PYTEST_NATIVE_COMPILER="$PWD/build/verify/pystachy2"`, with `PYSTACHY_HOME`
pointing at the checkout. Test modules run first, at most four at once. Only after they
finish do the JIT examples, AOT examples, failure controls and bundled upstream methods
run together, each with its own work directory. This ordering prevents tests from
competing with examples for the default directory's lock. The checks cover collection, fixture lifecycle,
unittest cases, package layouts, `conftest.py` hooks answered for by the comparison, `-k`/`-m` selection,
JIT/AOT parity, GC stress, failure controls and the bundled upstream fnmatch/textwrap
methods. The existing job runs once on code PRs, main pushes and manual runs;
documentation-only PRs retain their lightweight plan. Its artifact includes both
example-mode reports, `pytest-controls.json` and `pytest-upstream-bundled.json`.
Keeping this check outside Lint preserves the same coverage within the existing
job, worker and 15-minute limits.

The `example-cli` verification step runs in the `benchmarks` group: on x86-64 in
PR CI and on both architectures in full CI. `tools/check_example_cli.py` runs 24 tiny cases through
the actual `csvstat`, `latency`, `mailmerge`, `topk`, `urlstats` and `route` entry points.
These cover file loading, successful options, usage errors and rejected inputs;
every exit status, stdout byte and stderr byte must match the fresh pinned-CPython
oracle in JIT and AOT. The input fixtures must remain unchanged. Options that print
elapsed time are excluded, apart from the router's empty in-memory batch with its
defined zero-time report.

The step also invokes the existing `tests/upstream/json_repair/cli.py` checks (20
process cases, including output-file effects, compared with CPython in JIT and AOT),
replays the 943 recorded calls of the [JSON repair corpus](../tests/upstream/json_repair/README.md)
through native JIT and AOT builds of the port, each checked by `tools/json_repair_parity.py`
against the recorded CPython outcomes, and runs
`examples/agent/http_smoke.py` with CPython, JIT and AOT launchers. The latter
validates five requests against a local HTTP server, the response transcript and
the resulting workspace repair; it needs `curl` but no model service or credentials.
This is deterministic transport and execution coverage, with no performance threshold.
Each command has a timeout that terminates its process group, including children.
Failures identify the case, execution phase, command, timeout, exit status and both
output streams. `build/verify/example-cli.json` records completed case identities
and integration modes; verification and the aggregate gate reject missing or
duplicated work even if the enclosing step claims success.

For the same check locally, use `make example-cli-check` with `PY` set to the pinned
interpreter. `BENCH_COMPILER=build/verify/pystachy2` reuses a compiler verified from
the current tree. The runner uses a private temporary fixture directory, clears
inherited compiler options and shares its runtime cache across its small commands;
`--cache` can select an isolated cache for concurrent work.

The independent [Performance smoke workflow](../.github/workflows/performance.yml) runs on
main pushes, weekly schedules and manual dispatch, outside the PR budget. One job measures eleven small workloads:
scalar autograd, dense projection/softmax, fnmatch, mixed JSON parsing, repair-style scanning,
integer/float copies and mutable-global reads in a dynamic-Any opt-in module without observed identity,
heterogeneous cyclic graph deep-copy/checksum processing, and the
existing adapted pyperformance `regex_effbot`. The [kernel notes](../bench/smoke/README.md)
map each case to its coverage and limits. It builds each revision's
native compiler once, then compares a main push against its previous SHA, or a scheduled/manual
run against its selected reference, on one CPU with separate warmed caches and identical head workload sources.
This is a performance probe, not another bootstrap verification stage.

Each workload checks output against CPython and records three alternating base/head pairs:
JIT process/loop and AOT process/loop time. AOT build time is measured for each source file
on its first workload; later modes reuse those binaries. The graph case's loop metric is
processing CPU time, excluding graph construction; other loop metrics are wall time.
Each result records its `loop_clock`. A slowdown of at least 20% and 5 ms
triggers three more pairs. Both batches must meet the threshold with disjoint sample ranges
to emit an advisory Actions warning; other threshold crossings are `unconfirmed`.
Correctness, setup and measurement errors fail the job. Timing warnings do not gate merging.
Peak RSS and retained-memory costs remain separate measurements; this suite records timing.
The step summary and 30-day `perf-smoke` JSON artifacts retain revisions, toolchain, source
hashes, raw samples and same-run CPython controls. Each hosted compiler build is
single-threaded, so the two run at once before the process pins itself to one CPU, and
setup takes as long as the slower build rather than both
([#1547](https://github.com/den-run-ai/pystachy/issues/1547)). Each build may take 480 seconds,
recorded as `bootstrap_budget_s` beside each build's `wall_s` under `bootstrap`. The first
build to fail stops the other, and `phase` names its side. The job allows 15 minutes for
both builds, warmups and any confirmation batches. Atomic JSON checkpoints preserve
completed workloads during execution. Their `status` is `incomplete` until every workload
and the summary finish, `error` if a caught exception is recorded and re-raised, or
`complete` after success; `phase` identifies the current or last stage. A cancelled process
can leave an `incomplete` checkpoint, which must not be treated as a complete comparison.
There is no cross-run download or extra dependency. Locally on Linux, use
`python3 tools/perf_smoke.py --base /path/to/baseline --json build/perf-smoke.json`.

Weekly runs (Monday 08:23 UTC) compare current `main` against the fixed reference
`80840d264b2d4e76c21a8deec6db90ce6e3c5b22` from #853. Manual dispatch defaults to this
reference too, with an optional baseline override. Both revisions are rebuilt and measured
on the same runner each time; ratios therefore include cumulative changes since the reference.
These separate runs retain `perf-reference` raw JSON artifacts for 90 days, providing a bounded
history without adding work to PR or push runs. Download them from the workflow's run pages.
Compare a series only with matching reference, workload sources/arguments, measurement code
(including imported helpers), Python/LLVM and CPU/platform; do not gate on old absolute times.
Changing the reference or measurement inputs starts a new series. Keep the pin explicit rather
than automatically advancing it after a slowdown. This does not add a permanent history store.

Historical absolute times are unsuitable as gates: in the retained
[October 16 snapshot](benchmarks/pyperformance-2026-10-16-a74faae.json), 16 of 17 usable
AOT workloads had over 20% within-revision wall-time spread (excluding removed `deltablue`
and optimized-away `unpack_sequence`). This small monitor does not cover memory, full models,
end-to-end json_repair or all examples; broader benchmark history remains under #45.

### Weekly AOT performance

The eleven smoke workloads missed two AOT slowdowns: `words` after #667 and `float` after
#1268 ([#1302](https://github.com/den-run-ai/pystachy/issues/1302)). The separate
[Weekly performance workflow](../.github/workflows/performance-weekly.yml) runs on Mondays and
on manual dispatch, never on PRs or pushes. Its two jobs each build the head's compiler and a
base's: the fixed reference above, or main's first-parent commit of seven days before. They time
every adapted pyperformance port (its `seconds` line) and every `bench/*.py` microbenchmark (the
process) in AOT, with the head's workload sources and CPython's output, in three alternating
base/head pairs on one CPU. A slowdown of at least 10% and 2 ms triggers three more pairs; both
batches must meet it with disjoint ranges to emit an advisory warning. A workload that the base
cannot build or run correctly has no comparison, as a compiler may predate it; its head is still
checked. A head failure fails the job after the other workloads and the report. All commands,
including the concurrent compiler builds and confirmation runs, share an 11-minute deadline, leaving job time
for setup, reporting and artifact upload. A budget-limited report is marked incomplete. The
90-day `perf-weekly-*` JSON artifacts keep partial samples and each revision's failure. Replay a change locally with
`python3 tools/perf_smoke.py --suite weekly --base OLD --head NEW --only bench/words`.

### PR budget

A code PR can create **19 workflow job rows**, including the qualification job's one PR row
and the skipped legacy DCO job, plus the submission format job. Lint enforces at most **19 jobs across
all PR workflows**, **four native AOT shards and two workers per other task group**, and
**15 minutes per job**
(`tools/test_workflow_limits.py`). Path filters cannot hide a matrix
from the budget. Each test runner uses at most four processes within its worker.

| PR work | Jobs | Coverage |
|---|---:|---|
| Linux bootstrap | 1 | x86-64 compiler/runtime fixed points, one inference attempt for the compiler's source and verified compiler bundle. |
| Hosted | 1 | Half of the corpus (even positions): hosted/native IR, diagnostics and check parity; hosted driver end-to-end strata; then the first JIT quarter. The first safety worker compares the other half, since one job neared 15 minutes. |
| Native AOT | 4 | Disjoint quarters of the **complete** corpus in AOT: the first after the second of the **complete** corpus's JIT quarters; the second after the fourth JIT quarter and followed by the bounded Lean null/union proofs; the third followed by the selected programs with dynamic `Any` and with promoting ints, against fresh CPython oracles; the fourth followed by the selected cases JIT with GC stress, the back-out check on half of the selected cases and the sampled `cflags-O0` configuration. |
| Native JIT and variants (variants workers) | 2 | Six of the seven sampled configurations, three each, balanced by measured time, each worker's runtimes built side by side first; the fourth native AOT worker runs the seventh, `cflags-O0`. Then the first checks native program-cache invalidation and execution, the second runtime ABI, cache and GC controls, native thread-stack controls and Python tool calls through both Wasm backends: fixed costs beside the only steps of these rows that grow with a PR's changed cases. The job keeps its name. |
| Safety | 2 | The first compares the hosted IR's other half, with the Python-free rebuild beside it, then runs the selected cases Python-free; the second runs the third JIT quarter and the selected cases with the optimizer off, the sanitized rebuild beside them, then under UBSan, then scaling's first half and unwind stress. |
| Opt-in compatibility | 1 | Both runtime-cache checks, side by side; annotation widening and scaling's second half. |
| Contracts | 1 | Complete IR/runtime/FFI and behavioral contract checks. |
| Compiler GC | 1 | Collector-stressed self-compilation, alone, within its own 10-minute bound. |
| Benchmarks | 1 | The selected cases AOT with GC stress; correctness, BLAS and large upstream regex; the back-out check on the selected cases' other half. Pyperformance correctness runs in the qualification row. |
| Qualification | 1 | The Lean ratchet on the selected cases' programs, after the bootstrap, in a row of its own: with the rest of a native AOT worker it reached 15 minutes; then, with the restored compiler, the generated ASan controls, pyperformance correctness, the shared pytest example APIs and native runner qualification, which brought the safety, benchmarks, opt-in and hosted rows to or near 15 minutes. Main/manual CI run its O0 bootstrap comparison, native archive smoke and whole-corpus ratchet rows instead. |
| `Verification` | 1 | Confirms the selected plan. For code PRs, checks reports, profiles, selection manifests, counts and job results. |
| Lint, legacy check and submission format | 3 | Lint includes CPython port preservation and selected Lean kernel/checker controls. DCO always skips; submission format validates the title and description. |

`VERIFY_PROFILE=pr tests/verify.sh GROUP` selects this plan; plain `make verify` stays exhaustive.
`tools/ci_sample.py` selects deterministic representatives and changed/new cases, including
surviving cases affected by removed or moved fixtures. Workers and the gate use the same
`CI_BASE_SHA` and independently validate the selected manifest. Secondary configurations are
sampled; the normal native suite is not. PR reports explicitly identify the
`pr` profile and cannot certify full verification.
`backout-0` and `backout-1` run [`compiler_state_backout.py --all`](../tools/compiler_state_backout.py)
on the selected cases' halves (those at even and at odd positions), which hold the PR's new and changed
tests between them. Compiler state that a change adds must be backed out with the rest before the change
merges; the gate requires exactly each half's cases, each compiling the same in every mode. Each takes
its cases heaviest first (`tests/case_weights.txt`), so that no long case starts last. The same step runs the restart oracle,
[`inference_restarts.py --oracle`](../tools/inference_restarts.py), on those cases: each that restarts
must compile in one attempt from the facts its last attempt compiled with, to the same IR, or be
rejected so with the same status and messages, with `PYSTACHY_IRCHECK=1`.
Full runs still check the whole corpus in ten groups: in eight, the shards took 525 to 891 s of their
900 (full run 52887681317, whose backout-6 was cut at its limit), most of it the `decl` mode's
compiles, so ten keep each near 700 s on the slowest of those runners.

The two variants workers, and `native-aot-3` for `cflags-O0`, reuse the same verified bootstrap as the verification groups.
Every consumer checks source bytes, commit, architecture, toolchain,
workflow run and artifact hashes. Runtime caches stay private; Python-free and sanitized builds
remain independent. Pip downloads are cached by the pinned dependency files.
On full runs the separate qualification job reuses that run's x86-64 bundle and runs
`python3 tools/check_bootstrap_tier.py build/ci-bootstrap`.
It forces the production Make recipe to rebuild with an O0 temporary compiler and an O2 final
compiler, using the same checkout and a private runtime cache, with `PYSTACHY_DEBUG_LINES=0` because
the bundle's `ir` stages have no line tables. All three compiler and all three
runtime witnesses must match the standard bundle byte for byte; no path normalization is used.
The check revalidates source, toolchain and run identity after the build and requires the standard
bundle and verification report to remain unchanged. Consumers continue using the standard O2
bundle. The separate `build/bootstrap-tier/report.json` and `make.log` are uploaded as
qualification evidence. The same `archive` row then runs Python tool calls through both Wasm
backends with the restored compiler and uploads the code mode package (`pystachy-npm`): in a verify
group's row they took `native-2`, `opt-off-0` and `native-0` past 15 minutes in turn, while this row
took 323 to 370 s without them. Build durations and final executable hashes are diagnostic; performance remains
inconclusive until controlled measurements. Lint separately executes scalar and allocating native
programs at O0, O1 and O2, both normally and with program GC stress. These checks preserve the
existing job/worker/time limits and do not qualify lower tiers for general application use.
PR native work uses four JIT quarters and four AOT quarters, each with one execution mode.
Both modes retain every corpus case; the inexpensive rejection and parser checks repeat.
The aggregate requires every exact case/mode pair once and the producer's bootstrap identity,
including the native baselines deferred by opt-in checks. Each JIT quarter shares a job whose
other steps leave room for it (step times of PR runs 52829965355, 52856419955 and 52868690662 on the
release PR's sample of 388 cases, whose runners differed in speed by up to 1.5 times). The steps
whose time grows with a PR's changed cases (the sampled configurations, the opt-in, GC-stress,
optimizer-off, UBSan, Python-free and back-out checks and the Lean ratchet) share rows with as
little fixed cost as possible, so that each such row keeps room for about 150 changed cases (PR
run 52887671164, with none, gives the fixed costs). CI creates 16 job rows, including the
qualification row; all PR workflows together create 19.
The compact cache/GC group finishes both parallel cache checks before starting its
collector-stressed self-compilation, preserving the latter's ten-minute bound without
three competing compiler processes.
Native program-cache checks run last in the first variants worker, with the stage-2 compiler
that `tools/pr_variants.py` restored. [Issue #1178](https://github.com/den-run-ai/pystachy/issues/1178)
records historical slow jobs and the measured headroom acceptance criteria; configured
limits alone do not establish current run times.

### Sizing a pull request

A PR's checks grow with its new and changed cases. `tools/ci_sample.py` adds them to about 80
representatives, and the PR rows run that sample in every sampled configuration: seven variants,
optimizer off, UBSan, Python-free, GC stress, opt-in, back-out and the Lean ratchet, most in both
JIT and AOT. A case costs about its AOT time, not one count: in the v0.15.0-alpha.2 release PR,
the 45 of 312 changed cases that took over 2 seconds in AOT carried 81% of their 347 AOT seconds.

| PR runs | Changed cases | Their AOT seconds | Rows after the bootstrap | Rows cut at 15 minutes |
|---|---:|---:|---|---|
| 52756336120 (alpha.1) | 132 | about 57 | 7,110 s in 13 rows, the longest 695 s | none |
| 52829965355, 52856419955, 52860776226, 52868690662 (alpha.2) | 302 to 312 | 347 | about 9,300 s in 13 rows, 80% of their combined limit | three to five in each first attempt; none when 52868690662's four were rerun on faster runners |

(AOT seconds from run 52868690662's `tests-native-aot-*-times.log`, scaled to a runner whose median
corpus program takes 0.29 s in AOT.) Between the two, each AOT second of changed cases added about
7.5 seconds to the rows, over about 6,700 s for the representatives and the complete native corpus.
Runners differ: in run 52868690662 the median AOT program took 0.28 s in one row and 0.42 s in
another, so a row that averages 600 s can reach 870 s.

Keep a PR's changed cases within about **120 AOT seconds** and **150 cases**: the 14 PR rows then
average about 550 s on a typical runner. Give a new case that takes more than **2 AOT seconds**
(about seven median programs) to a tests-only PR of its own, with others up to the same total,
unless the change cannot be tested without it. To time cases, run
`PYSTACHY_CASE_TIMES=times.log tests/run.sh build/verify/pystachy2 aot CASE...` beside a few corpus
programs, twice (the first AOT builds in a fresh cache include the runtime's, about 7 s), or read a
PR run's `tests-native-aot-*-times.log` artifacts (milliseconds and case).

### Full verification

Pushes to `main` and manual runs execute all 51 verification groups on both Linux
architectures, except the back-out checks, which run on x86-64 only. They provide the exact-commit evidence required for releases. Local groups build
their own bootstrap; CI builds it once per architecture. Large upstream regex runs alongside
benchmark correctness, and Lint checks CPython port preservation. The full groups are:

| Group | Work after bootstrap |
|---|---|
| `hosted`, `hosted-1` | The CPython-hosted compiler against stage 2 on every corpus case, a half each (`tests-cpython` and `tests-cpython-1`): identical IR, messages and exit status (`tools/irsame.sh`). `hosted` also compares `check` results (`tools/irsame.sh --check`) and runs one case in 64 and a program of each hosted-driver path after the IR end to end, JIT and AOT. The x86-64 `hosted-1` job then checks generated native pytest runner parity. |
| `native-0`, `native-1`, `native-2` | Three disjoint thirds of the native differential suite, JIT and AOT. |
| `opt-off-0`, `opt-off-1`, `opt-off-2` | Three disjoint thirds of the native suite with IR optimizations disabled. |
| `python-free-0` through `python-free-5` | Rebuild with no Python on `PATH`; six disjoint sixths of the suite with that compiler. |
| `ubsan-0` through `ubsan-6` | Sanitized compiler/runtime; seven disjoint sevenths of the JIT/AOT suite. |
| `gc-self` | Collector-stressed self-compilation and identical-IR check. |
| `gc-ir-0` through `gc-ir-3` | Four disjoint quarters of the corpus: the compiler collecting every 1,000 allocations gives stage 2's IR, messages and exit status for every case and stage 2's `check` results. Each quarter also compares `runtime.py`. The x86-64 jobs then each check a fifth of the Lean corpus; `gc-jit-1` checks the other. |
| `gc-jit-0`, `gc-jit-1` | Two disjoint halves of the JIT suite with program GC stress, one case in 16 of each half with the compiler stressed too. Execution uses its own weighted partition, independently of the identity quarters. The x86-64 `gc-jit-0` job then runs runtime ABI, cache, GC and generated-code ASan controls. |
| `gc-aot-0`, `gc-aot-1`, `gc-aot-2` | Three disjoint thirds of the AOT suite with program GC stress, one case in 16 of each third with the compiler stressed too. `gc-aot-0` then runs the shared pytest example assertions, and `gc-aot-2` native thread-stack controls. |
| `dynany-optin-0` through `dynany-optin-2` | Three disjoint thirds of `tests/programs/`, opted into dynamic `Any`, compared with a fresh pinned-CPython oracle in JIT and AOT. |
| `python-int-optin-0` through `python-int-optin-2` | Three disjoint thirds of `tests/programs/`, opted into promoting ints, with a fresh pinned-CPython oracle in JIT and AOT and exact reviewed limitations. On x86-64, `python-int-optin-2` then runs the bounded Lean null/union proofs. |
| `runtime-cache` | The cached runtime's rules with both compilers, the two runs side by side; annotation-widening parity with CPython, native JIT/AOT and focused GC checks; then native program-cache invalidation and execution. |
| `contracts` | Runtime, IR, library and resource-bound checks, including 540 seeded dynamic-`Any` cases (90 typed/Any pairs) in JIT/AOT, normally and with program GC stress; independent steps run side by side. |
| `benchmarks` | Benchmark correctness/timings, real example CLI parity, JSON repair process cases and agent loopback HTTP; extended correctness checks reuse the verified compiler. |
| `scaling` | Every compiler-scaling shape, in two steps, shapes measured side by side; then, on x86-64, the Lean storage proofs. |
| `backout-0` through `backout-9` | Each checks a tenth of the corpus with [`compiler_state_backout.py --all`](../tools/compiler_state_backout.py): backing out compiler state must leave every compile unchanged. Each also runs the restart oracle ([`inference_restarts.py --oracle`](../tools/inference_restarts.py)) on its cases: every case that restarts compiles once from its final facts as its attempts did, and a shard holds at least one. x86-64 only, since they compare the hosted frontend, which no target changes. A PR runs `backout-0` and `backout-1` on the halves of its selected cases instead, in `native-aot-3` and `benchmarks`. |

GC identity and JIT execution have separate job budgets. The aggregate still requires
all four identity quarters and every execution shard; case selection and stress intervals
are unchanged. The PR matrix retains its existing groups and budget.
A failed group leaves the others running. The aggregate checks are
`make verify (Linux x86-64, LLVM 18, Python 3.13)` and
`make verify (Linux ARM64, LLVM 18, Python 3.13)`. For pull requests, maintainers
verify `Verification`, `make lint (ruff, shellcheck, clang -Wall -Wextra)` and
`Submission format` on the current revision before merging. Branch protection should
require all three checks, including for administrators. The legacy DCO check remains
always skipped so its existing branch-protection requirement can stay in place.
[Issue #766](https://github.com/den-run-ai/pystachy/issues/766) records the enforcement
work; [CONTRIBUTING.md](../CONTRIBUTING.md#ai-assistance-and-review) describes the
review and submission requirements.
Each report gate requires every group to succeed. It rejects missing or unexpected stages,
inconsistent source revisions or toolchains, different bootstrap IR, and missing or
inconsistent bootstrap provenance.
Bootstrap and report artifact names include `x86_64` or `aarch64`; the final report
merger checks that every input names the expected native machine. An x86 report renamed
to look like an ARM artifact is rejected. Combined reports are `x86_64-verification` and
`aarch64-verification`; download the corresponding `MACHINE-verification-*` artifacts
and use `tools/merge_verification.py DIRECTORY --machine MACHINE -o REPORT.json` to
reproduce either full gate. Main and manual runs require both architectures, except for the
x86-64-only `backout-*` groups (`merge_verification.X86_ONLY_GROUPS`). PRs run the
x86-64 aggregate; full CI and Installation retain ARM64 coverage. To reproduce
the PR aggregate, use `--profile pr --machine x86_64` and the same `CI_BASE_SHA` as the
workflow run. Its combined report is labelled `pr` and requires every compact group. Lint
checks that each profile's group list matches the workflow matrix.
Reports and logs are uploaded as workflow artifacts, together with the generated dynamic-`Any`
fuzzer programs. The gate requires its complete 3-program/540-case budget, including 90 typed/Any
parity cases, all four execution modes, program GC interval 1 and zero mismatches.
`python3 tools/annotation_widening.py --report widening.json` discovers directly called,
undecorated module functions with one return and concrete scalar signatures in dynamic-`Any`
entries. It widens only the parameter and return annotations. It also recognizes the
`list[int] -> Any` boundary and widens its parameter. Imported support modules, declaration
markers, generic and generator signatures, decorated functions and indirect calls keep their
annotations. Each pair must first produce the same successful output with empty stderr under
pinned CPython. Both forms then run against their own recordings in JIT and AOT with the
entry's integer policy. Both profiles require the native-list alias fixture and run it
and the scalar identity fixtures again with collection at every program allocation.
The opt-in worker runs `--profile pr` for focused checks and the full profile on main and release.
Reports give exclusion counts and every qualified function and native result. Expected compiler
rejections require the exact case, mode, diagnostic, streams and status in
`tools/annotation_widening_exceptions.json`. Local shards use `--shard-index` and `--shard-count`.

The dynamic-`Any` opt-in sweep copies the test fixtures into an isolated directory, adds the
opt-in pragma to each selected program and records CPython's output on that same source.
It reuses the ordinary harness's stdin, import-path, `/dev/full`, signal and diagnostic handling.
The committed exception manifest identifies exact cases, execution modes and observed failure
signatures; unexpected passes require removing stale exceptions, and new failures fail the job.
The report gate verifies the full corpus and exception hashes, exact shard membership, every
case/mode result and complete oracle/check counts. Generated copies and failure logs remain in
the workflow artifacts. Run locally with `make dynany-optin`, or select a shard with
`DYNANY_OPTIN="--shard-index 0 --shard-count 3"`. This sweep covers normal JIT/AOT execution;
program GC stress remains covered by the separate generated parity checks and existing corpus.
Both sweeps run a program on every CPU; AOT builds are about 80% of their time. In CI, and in
`tests/verify.sh all`, they pass `--native-suite`: the same run's `tests-native` steps execute
every unchanged program with the same compiler, JIT and AOT, so the sweeps leave to them only the
baseline rerun of an exact expected failure and the AOT check of a program whose opted-in LLVM IR
and fresh CPython recording are byte-identical to the original's (`native-ir` rows, about a
quarter of the corpus). Every JIT check and every other AOT check still runs opted in, and the
aggregate rejects such reports without a complete stage-2 JIT/AOT `tests-native` suite. The logs
list only checks that neither passed nor were left to `tests-native`; the summary line counts the
latter. `tests-native` never runs with GC stress, so `python_int_gate.py` refuses
`--native-suite` with `--gc-stress`.
The promoting-int sweep uses the same isolated-source and CPython-recording contract. Its
report is checked against the current corpus, reviewed manifest and consumed source hashes,
and binds the executed native compiler by its SHA-256. The aggregate rejects missing shards,
duplicate case/mode pairs and inconsistent compiler identities. Promotion regressions added
with their explicit pragma are also included in the existing full GC JIT/AOT suites, which
collect at every program allocation; the normal opt-in sweep does not claim GC-stressed
execution. Artifacts retain each shard's report and reproduced sources for diagnosis.
A failed producer blocks its consumers
and fails the final gate; there is no fallback to an older compiler.

The combined report's duration is bootstrap work plus the longest consumer group's verification work;
`ci.runner_seconds` measures aggregate work. Queueing, setup and other steps add to elapsed
workflow time. The 15-minute limit applies to each verification job.

GC artifacts retain per-case wall times in `verify/gc-ir-N-times.log` (both compiler
invocations and their comparison), with runtime and syntax checks in separate
`gc-ir-N-runtime-times.log` and `gc-ir-N-check-times.log` files. Execution samples
and remaining cases have `gc-jit-N-sample-times.log` and `gc-jit-N-suite-times.log`,
and corresponding `gc-aot` files. Each line is `MILLISECONDS CASE`; timings require
GNU `date` and do not affect the comparison or test verdict.
Identity timings are appended as cases finish, retaining completed work if a later
case reaches the job limit. Their row order can differ between runs.

The full GC identity quarters use `tests/gc_case_weights.txt` when present, falling
back to the ordinary case weights otherwise. GC weights measure stressed compiler
work, which can be large for imports whose programs run quickly. JIT halves and
AOT thirds use ordinary JIT/AOT weights for execution and its deterministic
compiler-stressed sample. Changing the identity weights therefore leaves the
execution partition, order and sample unchanged. Each partition covers the full
corpus; the aggregate requires all four identity quarters and every execution shard.
The PR profile retains its sparse selection. Weight changes affect placement and
order, never coverage or stress intervals.
A GC table `reserve W0 W1 W2 W3` row would supply initial weights before balancing identity
cases, in the table's weight units; a missing table or reserve row means zero reserve.
The current table has none. Its header names the commit and CI run whose x86-64 and
ARM64 `gc-ir-N-times.log` files it was refreshed from: each case's wall time for both
compilations and their comparison, scaled to the median corpus program. JIT samples
also enable the IR checker through `tests/run.sh`'s default.
Refresh GC weights with `tools/case_weights.py -o tests/gc_case_weights.txt` and
all four quarters' `gc-ir-N-times.log` files from one completed run; runtime, syntax and
execution timings describe different work and should not be mixed into that table.
`tools/case_weights.py` writes case weights only, so it does not carry a reserve into
potentially different units. Identity now has its own jobs; do not reserve JIT work
when refreshing its weights. Check identity balance and each independent job's time
before adopting the refresh.

GC self-compilation collects every 7,000 allocations and has a separate ten-minute bound.
At 1,000 it spent 23 minutes on 15,543 full-heap collections, and at 5,000 the compiler of
v0.7.0-alpha.1 spent 590 seconds on 7,734, against the bound: collection is nearly all of its
time. The wider interval still exercises thousands of collections without dominating CI.
The compiler collecting every 1,000 allocations is checked by identity, once a run: `gc-ir-0`
through `gc-ir-3` run independently of JIT and compile the cases of four disjoint quarters of
the corpus (`gc_shard_cases`, balanced as above) with it and with stage 2 unstressed, through
`tools/irsame.sh` (`rt` for `rtmode_*` cases, with the IR check on), and require the same IR byte
for byte, the same messages and the same exit status for every case, the same IR of `runtime.py`,
and the same `check` output and status for every `syntax_*` case (`tools/irsame.sh --check`). The
GC suites then collect at **every program allocation** (`PYSTACHY_GC_STRESS_PROGRAM=1`) and run
every case of the corpus once in each mode, rejection and syntax checks included, compiled by
stage 2 unstressed: JIT in two halves balanced for execution, AOT in three thirds. Each suite used to
compile every case with the stressed compiler, in each mode; where the IR is the same, the LLVM tools
build the same program from it, so the second compilation only repeated what one identity check
shows, at about twelve times the unstressed frontend's cost (on one case in ten of the corpus, on
one core, the stressed frontend took 62% of a GC JIT run and 28% of a GC AOT run). One case in 16
of each job's shard still runs end to end with the compiler stressed too: the cases at positions
4 (JIT) or 12 (AOT) modulo 16 of the shard in weight order, heaviest first. Drawn from
the job's own shard, the sample stays in it when the execution weights change and is
the same on every runner. Its positions do not guarantee a proportional share of
work; the per-case timing logs show its actual cost. Offset 0 would put each shard's
heaviest case in every sample, and the two modes' offsets
differ, so that they stress different cases where their shards' orders agree. The sample runs
first, in a runtime cache of the GC steps' own (`build/verify/gc-cache`, which each run starts
empty), so the stressed compiler builds the runtime that the job's GC tests use, and the driver's
cache, `opt`/`lli` and `clang`/link paths after the IR run under stress; the program-stressed run
takes the shard's other cases. AOT keeps three jobs: projected from the same measurements, two
would each take about 11.2 minutes of work, over the ten-minute target, and three take about 7.7.
Identity ran in thirds since the typed-IR verifier, which the IR check runs under stress too, made
each x86-64 half take about 11.5 minutes, against 8 on v0.6.1, and one reach the 15-minute limit.
It runs in quarters since x86-64 thirds, with a third of the Lean corpus each, took up to 13.9
minutes, and one reached the limit in run 52935022836. Self-compilation, the four identity quarters and the five execution suites use separate runners
and report their own durations.
The final gate requires all ten groups, both execution modes, the intervals (1,000 for `gc-ir`
and the samples' compiler, 0 for the program-stressed runs' compiler, 1 for every program),
distinct shard identities, each sample's identity (its period and its mode's offset, as many
cases as its shard has positions at that offset, and with the program-stressed run's cases as
many as the shard holds) and complete counts for every run: each mode's runs and samples together
make as many checks as `tests/verify.sh` counts in the whole corpus in one mode (each report's
`sources.mode_checks`), and its shards hold `sources.corpus_cases` cases between them; the
`gc-ir` quarters together compare `sources.corpus_cases` cases and `sources.syntax_cases` checks
with no difference. It rejects GC suites without all four `gc-ir` quarters, even in a contract that
omits them. `tests/verify.sh gc-stress` still runs all GC checks locally with one bootstrap;
`gc-ir` runs the four identity quarters, `gc-jit` those and the two JIT halves, and `gc-aot` the
three AOT thirds.
The native and opt-off suites run in thirds, Python-free in sixths, and UBSan in sevenths
(`tests/verify.sh`'s `shard_cases`). The gate requires each
shard's identity and complete count, and that the shards together make as many checks as an
unsharded suite: the JIT and AOT shards as many as `tests/verify.sh` counts in the whole corpus
(each report's `sources.suite_checks`; opt-off's once per `PYSTACHY_OPT` setting), and the UBSan
sevenths, which run in each mode, twice `sources.mode_checks`. Locally, `native` and `opt-off` run
all three of their thirds, `python-free` rebuilds the compiler once and runs its six sixths,
and `ubsan` builds the sanitized compiler once and runs its seven sevenths. Each such build is one
process at a time; in a group without `gc-self`, it starts as a background job right after the
bootstrap, beside the group's earlier steps, and its first shard waits for it (in that step without
`ps`). The shard's `seconds` then count the wait and its tests, and `rebuild_seconds` the build's
own time.

Every such suite is sharded by `tests/corpus.sh`'s `corpus_shard` (`tools/shard_cases.sh` for the
coverage and variant workflows): the cases are taken heaviest first by their weight in
`tests/case_weights.txt`, each joining the shard whose total weight is least so far, and each
shard lists its cases heaviest first, so that `tests/run.sh`'s workers do not end on a long case.
Every corpus case joins exactly one shard whatever the table holds: a case it lacks weighs its
kind's default, and a stale or malformed entry counts for nothing, so the table can cost balance
but never coverage. Integer weights and the C locale make the shards identical on every runner. A
weight is a case's time in thousandths of a median program's. The suite steps of `native`,
`opt-off` and `ubsan` keep their per-case times (`build/verify/*-times.log`, from
`PYSTACHY_CASE_TIMES`) in each group's artifact; refresh the table from one run's native thirds:

```sh
python3 tools/case_weights.py x86_64-verification-native-0/verify/tests-native-0-times.log \
  x86_64-verification-native-1/verify/tests-native-1-times.log \
  x86_64-verification-native-2/verify/tests-native-2-times.log
```

Use the `aarch64-` artifact prefix for ARM64 timings. Keep architectures in separate
timing series. The table was refreshed from the x86-64 native thirds of
[CI run 52829965937](https://github.com/den-run-ai/pystachy/actions/runs/52829965937)
(they timed all 7,403 cases), when about 230 new library-heavy cases without a weight left the
PR's AOT quarters at 829 to 1,404 s of case time (PR run 52829965355); the refreshed table puts
those quarters' times at 1,104 to 1,140 s. The table before it, from the native thirds of
[CI run 52763697135](https://github.com/den-run-ai/pystachy/actions/runs/52763697135)
(`--keep`; they timed 7,138 cases), came when the corpus outgrew the weighed half that
`tools/test_verify_case_weights.py` requires. The table before that came from the native halves
of CI run 40753601291 (`--keep`; they timed every case), before architecture-prefixed artifact names.
It replaced a first table made from the 2-second file times of the promoting-int sweeps of runs
40719438561 and 40731629369 and a one-core local run of the deviations and rejections. Judged by
that run's opt-off halves and UBSan thirds, which it was not made from, the heaviest shard exceeds
an even split by 0.2% for halves and 0.4% for thirds, against 0.4% and 1.9% with the first table.
The runners vary far more: in that run a `znver3` runner took 1.2-1.4 times as long per case as a
`znver4` one (the native halves took 598 s and 429 s), so a job's time depends mostly on the
runner it lands on. Since a half took 10.0-10.4 minutes on `znver3` runners in that run, native
and opt-off run in thirds. UBSan thirds took 10.85 and 10.87 minutes in CI run 40764559484,
so UBSan was split into four quarters with an independent sanitized rebuild in each CI job.
In [CI run 43263073296](https://github.com/den-run-ai/pystachy/actions/runs/43263073296),
full x86-64 UBSan jobs reached 13m14s and Python-free reached 12m57s, so UBSan moved to five
shards and Python-free to four. In run 52929148566, UBSan fifths still took up to 13m24s and
Python-free quarters 12m45s on slow runners, whose sanitized and Python-free rebuilds alone took
329 and 278 s of each job, so UBSan moved to six shards and Python-free to five. In run
52949927532 they still took up to 703 and 705 s, too close to the limit at the 1.8 times
between runners that run showed: UBSan now uses seven shards and Python-free six, retaining their
complete corpus and mode counts. The 15-minute job limit is unchanged.
The CPython-hosted compiler is checked by identity rather than by executing its output again:
`hosted` requires its IR (`rt` for `rtmode_*` cases, with the IR check on), every message and the
exit status to equal stage 2's for every case (`sources.corpus_cases`): `tests-cpython` compares the
cases at even positions of the corpus in C order and `tests-cpython-1` the others, and the gate
requires each half's count (`HOSTED_IR_SHARDS`). A PR runs `tests-cpython-1` first in `safety-0`
and a full run gives it a job of its own (`hosted-1`), because the whole comparison took 9.5 to
15.3 minutes of one 15-minute job. It requires its `check` results
for every `syntax_*` case (`sources.syntax_cases`; both counted in `tests/corpus.sh`'s corpus), each
comparison in a worker per CPU. The LLVM tools build the same program from the
same IR, and the `native-*` groups run every case's stage-2 output in JIT and AOT, so executing
the hosted compiler's identical output again added no coverage; it replaced three jobs, whose
Verify steps took 24.3 minutes together in run 40719438561 (a historical measurement). A sample
still runs end to end with the hosted compiler, so its driver's `run`, `build` and `check` paths
execute in this job too, as they do in `runtime-cache`, `jit-dead-code`, `unicode-audit`,
`compile-limits` and `scaling`: shard 0 of 64, and the first program in C order of each kind whose
run takes the hosted driver past the IR along a path of its own (`tests/verify.sh`'s
`hosted_strata`): one that sends itself SIGINT, one with `NAME.full`, one with `NAME.in`, one with
`NAME.path`, and one that imports a module named `ffi`. The step reports the sample and the
program of each kind, and fails if a kind has none; the gate requires every kind, each a program
of the checkout's corpus of that kind and in the sample. The maintainer accepted this identity
check with its stratified end-to-end sample on 2026-10-28.

The `unicode-audit` contract also runs `tools/bytescanprobe.c` normally and with GC
stress. Its independent scalar oracle covers all byte values, alignments, tails,
delimiter predicates and range boundaries. Guard pages expose reads outside the
declared range, and deterministic word/scalar counts ensure long spans retain bulk
scanning. Run it independently with `make bytescanprobe`; its timings are not gates.
The same contract runs `tools/floatprobe.c` in both modes: six deterministic
allocation checks and 64 exact-terminator guard-page spans. Suitable ASCII
float strings need no parser temporary; trailing whitespace and underscores
retain bounded copies. Run it independently with `make floatprobe`.
The compiler-scaling check is split by shapes: `scaling-0` checks those of `SCALING_0`, about
half of the lines the CPython-hosted compiler executes, and `scaling-1` every other shape of
`tools/scaling.py` (its `-x`), so a new shape is checked as well; the gate requires the two to
check every shape once. Both run in the `scaling` group with `tools/scaling.py -j`, one shape per
CPU (`PYSTACHY_JOBS` if set): `--check` compares counts, which do not depend on the load, so its
seconds there are informational; measure timings with `-j 1`.
The `contracts` group runs its steps in four phases (`tests/verify.sh`'s `contracts_*` lanes), after
one runtime build per compiler so that each step finds the warm cache it found when the steps ran
one after another: `check-ir` and `rt-abi`, which use every CPU; the SIGINT lane, beside which
`rtcheck`'s lane, the longest (389 s of one CPU in PR run 52829965355), starts and runs on through
the next phase, where three more lanes run; then `compile-limits` alone, since each compiler
invocation must stay under ten CPU seconds and a busy sibling thread can add to CPU time.
`compile-limits.log` records user and system CPU time together for each
invocation, including failures. `contracts_a` runs `aot-dead-code` after `inherited-ast`; both report
through the aggregate gate. A shell's background job starts with SIGINT and SIGQUIT ignored, so the
steps whose programs take SIGINT (`ffi`, `select-io`, and `jit-dead-code`'s descriptor and disposition
probe) are in the shell's own lanes, `contracts_fg` and `contracts_d`. Each lane keeps its
steps' records and the shell appends them in the plan's order; a lane that ends before a step
reports fails that step (`lane_ended`). `tools/test_verify_contracts.py` checks the order, the
overlap, that nothing runs beside `compile-limits`, the SIGINT disposition and both failures. `runtime-cache` runs `tests/cache.sh` for
the two compilers at once: each run has its own home, LLVM wrappers and temporary directory.
On TERM, or SIGINT as Ctrl-C sends it, `tests/verify.sh` ends every process its background jobs
started (the lanes and the background `tests/cache.sh` run, `stop_jobs`), not their shells alone,
whose programs would run on into `build/verify`; `tools/test_verify_contracts.py` checks that none
survives.
The final report job allows ten minutes for artifact downloads and validation.

The compiler state controls (`python3 -m unittest discover -s tools -p
'test_compiler_state*.py'`) run in Lint. They check declared Frame mappings,
successful dry emission restoration, known restart rewinds and the nested-state
probe's ability to detect entry leaks and failed restoration. The standalone
`tools/compiler_state_nested_probe.py --strict` reports known #822 violations
on the historical baseline; its success is not asserted by the mechanism tests.
These checks cover the listed boundaries, not exhaustive state ownership or safe
retention of every semantic discovery. The hosted dry-call fixture lives in
`tools/fixtures/compiler_state_dry_template.py`; native regressions remain in the
normal differential corpus. Historical investigation and raw evidence are linked
from [PR #818](https://github.com/den-run-ai/pystachy/pull/818).

The runtime-mode controls require `runtime_ir()` to restore the exact entry state
of `MODULES["_rt"]` on success and failure, including an absent entry or an existing
false value. Failures during loader construction, loading and generation exercise
the actual cleanup boundary; removal and incorrect-restoration mutations must fail.
A real compiler-error sequence checks that a failed runtime compilation cannot
make a subsequent ordinary program import the internal `_rt` module.

`tools/compiler_state_globals.py`, also tested by that Lint pattern, inventories
module-level containers under the compiler's declaration conventions. Every
container is classified as a reviewed lookup table, restart-rewound state,
load-reset state, or currently retained state. It rejects unclassified containers and new writers,
including direct writes, imported names, simple local and default-argument aliases,
assignment expressions and nested subscripts. Module subscript aliases retain possible
source owners for later mutation checks without declaring scalar-capable reads as
new containers. Import and alias propagation can retain multiple possible owners
across rebindings; reports require review. Explicit re-export chains preserve those
original owners; qualified
exports expand only to attribute-path depths referenced in the scanned source, so
module-object import cycles remain finite. Container annotations include explicit
builtin/typing import aliases, quoted forms, unions, `Optional` and `Annotated`
wrappers; metadata is not treated as a type. Direct bound and builtin unbound
mutator calls include in-place dunders and reinitialization, with explicit import
resolution and lexical builtin-name shadows. Callable alias/effect inference remains
outside the check. Loop, context, exception and pattern targets, plus named
definitions, participate in global-rebinding and local-shadow checks without
inferring aliases from arbitrary iterators or context managers. The four rewind
classifications are tied to the executable restart controls; removing a rewind must
still fail those controls. `Loader.program()` rebuilds `FILES` and `DYNFILES` together
before parsing each program, including runtime loads and compilation restarts. Hosted
sequence tests cover both dynamic-Any opt-in directions, successful and failed calls,
imports, runtime interleaving and removal of either reset. The main source diagnostic
name remains caller-owned (`diagnostics.SRC`); imported diagnostics use the current
file table. These process-global tables do not provide concurrent compilation isolation.
`diagnostics.CAPTURED` is separately observer-owned retained state: capture is off by
default, and `diagnostics.fail()` is its only compiler writer, appending a terminal
diagnostic after any retry guards. The [inspection tool](compiler-inspection.md)
clears it before each request in a fresh worker process and reads it after compilation
returns or fails. The observer also supplies `CAPTURE` and `PHASE`; neither a loader
reset nor a restart clears its report. The external worker reset is outside this
compiler-source inventory, and does not establish safe in-process session reuse.
The capture tests preserve legacy rejection output, and inspection tests exercise a
failed request followed by a repaired import in another worker. Inventory controls
reject an added capture writer or a stale declaration of the existing writer.
`program_cache` owns state for a CLI cache attempt, retained across inference retries.
`start()` clears its source, import-probe, static input and toolchain-layout snapshots, resets validity
and enables tracking; `stop()` only disables tracking. A conflicting snapshot stays
invalid through every retry. The settled static hash memo and its last-loaded cache
root persist across attempts in the process; hashes can also be loaded from or
published to the private disk memo. The inventory checks direct resets and flag/memo
writers. Snapshot insertion through `_record(table, ...)` is a parameter-mediated
effect outside this scanner; the cache tests cover capture, conflicting retries and
publication. This state does not provide concurrent in-process compilation isolation.
`GLUE` and `SPECSHOW` currently retain discoveries across restarts; the inventory records
that behavior without certifying its safety. This is a hosted drift check, not a
whole-program effect analysis: arbitrary helper calls, object-attribute aliases,
unannotated factory results, and effects inside class bodies, anonymous function
bodies or comprehensions require review. Lambda defaults are scanned in their
defining scope. Method scans include local classes and preserve their enclosing
function aliases. Straightforward class field/import declarations can supply method
defaults, but class fields are not method closure variables; conditional class
initialization and control-flow-sensitive alias retention still require review. One explicit alias exception
covers `gen_verify` borrowing `NOLABELS` as `out`; its copy-before-write control
flow still needs review. The checker has no native
compilation overhead and does not establish that lookup tables are deeply immutable.

The [Lint workflow](../.github/workflows/lint.yml) runs alongside CI: `make check-fast lint`,
report-gate tests and recording checks use the pinned CPython and require no compiler bootstrap.
When Lean validation is selected, Lint builds and audits the pinned checker first;
`make check-fast` then runs all boundary test groups once with missing checkers treated as
errors. Ordinary local `make check-fast` retains its existing optional Lean behavior.
`make check-fast lint` and the verification-harness and compiler-state control suites
start first as three isolated processes; `make check-fast` runs the two halves of its unit
tests at once. Every other Lint command, `make check-recordings` included, is a queued task in
the same step; [`tools/lint_controls.py`](../tools/lint_controls.py) runs at most four tasks at
once, longest first, so the queue fills CPUs as suites finish
([#1525](https://github.com/den-run-ai/pystachy/issues/1525)). On slower runners Lint's work
still nearly fills its 15 minutes ([#2272](https://github.com/den-run-ai/pystachy/issues/2272)).
Lint runs every task even after a failure, prints the logs separately in command order,
reports each task's time and result on standard error, and fails if any command fails; the
same coverage runs for documentation PRs, main and manual runs. The coordinator preserves
normal SIGINT handling, starts no queued task after cancellation, cancels every process
group and reaps the suite processes before returning from SIGINT or SIGTERM cancellation.

The verification-harness tests run the real `tests/verify.sh` and Makefile bootstrap with
compiler doubles. The doubles take their bootstrap stage (`build`, the fixed points' `ir`
and `rt`, and stage 3's one inference attempt) and the scripts the bootstrap runs from
`tools/verify_doubles.py`; `tools/test_verify_doubles.py` checks both against
`tools/self_compile_once.sh`, `tests/verify.sh` and the Makefile. A change to the
bootstrap's interface is then made in that module, not in each double.

Generated-user and generated-runtime ASan controls run in the qualification job's PR row on
code PRs and `gc-jit-0` on main pushes and manual runs, using
LLVM 18 and its compiler-rt runtime. All four tests in `tools/test_runtime_asan.py` run there;
every other `test_runtime_*.py` file runs in the second variants worker on PRs
and the x86-64 `gc-jit-0` job on full runs, each module in a process of its own, four at once
(`tools/run_test_modules.py`, which fails when any module does; in one process they took 214 s,
130 of them `test_runtime_c_cache.py`). Those controls retain real-driver C-cache
integration, sanitizer setup, and both positive and negative CPU-buffer ownership probes.
They run after each worker's existing checks, the C-cache test with at most its two
concurrent producers. This preserves code verification coverage with the same jobs,
workers and 15-minute timeouts while keeping native controls out of Lint's budget.
Each controls step is required by its job's result and the aggregate gate;
documentation-only PRs use the existing plan that skips native verification.

`make check-repository`, included in `check-fast`, rejects root `research` paths in
the Git index and tests the gate against temporary repositories. It checks tracked
files even when ignored; local untracked experiments are outside the merge gate.
It also fails on a tracked hand-written source above 512,000 bytes, past which GitHub
shows a file without highlighting, but for the generated data files that
[`check_repository_hygiene.py`](../tools/check_repository_hygiene.py) names, and on parts of
`runtime.py` that disagree with [`split_runtime.py`](../tools/split_runtime.py)'s table
([the files of `runtime.py`](runtime-in-subset.md#the-files-of-runtimepy)).
Review still checks for research dumps, transient handoffs and unapplied patches
in other directories; curated reports and maintained tests are allowed.
[`check_doc_links.py`](../tools/check_doc_links.py) checks that every relative link in the
tracked Markdown names a tracked path, and that each anchor names a heading or an `<a id>` of
its Markdown file, as GitHub derives anchors; it skips external links and code.
It also validates every GitHub Actions workflow with actionlint 1.7.12, installed
from its SHA-256-verified release archive. To run the same check locally, install
that [upstream version](https://github.com/rhysd/actionlint/releases/tag/v1.7.12)
and run `actionlint -pyflakes=` from the repository root.
Embedded shell checks remain enabled, using the pinned `shellcheck-py` executable;
Pyflakes integration is disabled, so embedded Python snippets are not linted here.
Ruff checks the repository's Python files separately.

The same Lint job builds and audits the optional
[Lean payload-guard prototype](../tools/lean_boundary/README.md) on every main push
and manual dispatch. For PRs, it checks the cumulative merge diff for changes to
the prototype, compiler, inspection exporter, boundary tests, Makefile, Lint workflow or
Python/development dependency pins. Missing merge history runs the check;
documentation-only PRs skip it. The selector has temporary-Git-history controls.
It builds the checker with pinned Lean 4.35.0, then runs the kernel, adapter and negative
controls once through `make check-fast`, requiring the checker. No extra PR job is added.
Lint and verification cache only the pinned release archive. `tools/setup_lean.py` checks
its SHA-256 on every restore, downloads a verified replacement for a missing or corrupt
archive, and extracts a fresh toolchain. Compiled checkers and proof results are not cached.

Complete Lean corpus sweeps run on main and manual CI. The x86-64 `gc-jit-1` and `gc-ir-0`
to `gc-ir-3` groups each run a fifth of `make check-lean-corpus` (`--shard 0/5` to `4/5`, every
fifth program of one sorted selection) in four workers after their verify groups: the
corpus tool's tests
(`tools/test_lean_corpus.py`), then each dynamic-`Any` test program compiled by
the hosted compiler, failing unless Lean proves every dynamic payload read guarded
and every [unchecked list read and dict entry](../tools/lean_boundary/ACCESS.md) in
bounds and live, followed in `gc-jit-1` by `make check-lean-int` for promoting-integer
[fit claims](../tools/lean_boundary/INT.md). Reports are uploaded as
`lean-corpus.json` and `lean-int.json`. Full-run x86 `scaling`
runs `make check-lean-storage` for [storage guards](../tools/lean_boundary/STORAGE.md),
including programs that import opted-in modules, and upload `lean-storage.json`.
Code PRs run `make check-lean-guards` in the x86 `native-aot-1` job, and full CI in `python-int-optin-2`, on the explicit
`null_guards.py`, `null_reloads.py`, `union_effects.py`, `union_guards.py`, `union_split.py`,
`union_memory.py`, `union_defaults.py`, `gc_arrays.py` and `field_init.py` examples, uploading
`lean-guards.json`. The selection and its limits are recorded in
[GUARDS.md](../tools/lean_boundary/GUARDS.md). These enforce bounded null/union guard,
field-initialization and collector-scanning coverage; the strict full-corpus guard command remains an investigation tool with
unsupported forms, not a passing whole-corpus gate. `make lean-report` runs every check over
the whole corpus, locally, and rewrites the small committed
[report](../tools/lean_boundary/REPORT.md) of their counts and unproved functions. Run it
after a change to typed IR, to a pass a Lean check covers or to a checker, and commit the
report when it changes; `python3.13 tools/lean_report.py --status` names the inputs that
changed since.

The Lean ratchet, [`lean_ratchet.py`](../tools/lean_ratchet.py) (`make lean-ratchet`), runs
those checks against [`BASELINE.json`](../tools/lean_boundary/BASELINE.json), which lists
each function a check leaves unproved in each program, named without its specialization
number. A function it does not list, a program that does not compile or a check that does
not complete fails the job. A listed function that is now proved is only reported, so a
change that proves functions outside a PR's sample does not fail main; `--update PROGRAM.py`
rewrites a program's entries, and `--from-records build/lean-report.jsonl` rewrites the
whole baseline after a complete `make lean-report` of the same compiler and checkers, whose
commit has the same corpus programs and files they import (`.path` directories included).
Full runs check the corpus in six shards (`--shard I/6`), in the `lean-ratchet-0` to `-5`
rows of the `qualification` job, beside its `archive` row. The ratchet compiles with the
hosted compiler, so the rows need no bootstrap.
Sixteen shards added 1.7 to 4.1 minutes each to verify groups (34 minutes of checks in all),
so each row should take about six minutes. A PR checks the programs of its sample
(`--cases build/verify/pr-cases.log`, which the row selects as its verify groups do, from the
bootstrap's `CI_BASE_SHA`) in that job's one PR row, `lean-ratchet-pr`, the row its skipped
job showed: in `native-aot-1`, after that row's AOT quarter, the release PR's 283 programs took
369 seconds and the job to its 15-minute limit on a slow runner. `--shard I/N` with `--cases`
checks the programs at positions I modulo N of those the file names. Each row uploads
`lean-ratchet.json`, with each program's seconds. Arithmetic reports separately
count actual checked overflow reconstructions and other observed arithmetic.
The corpus, promoting-int and storage sweeps and the ratchet use four local processes, the bounded
guard proofs two, within existing jobs and their 15-minute limits; storage in two took `scaling`
to its limit in run 52935022836.
On full runs, the corpus and integer proofs start after the verify group finishes;
runtime-cache and program-cache probes retain their own job. This keeps those
cache checks from sharing a time budget with the complete Lean corpora.
Lint runs none of these corpora. The bridge's Python tests also run in
`make check-fast`; they skip executable checks when Lean has not been built.
The dedicated target requires executable checks and fails if the executable
is missing. Lean is a development-only dependency for this bounded prototype.

`make typecheck` uses the mypy version pinned in `tools/requirements-dev.txt` and
the scope in [`mypy.ini`](../mypy.ini): `pystachy.py` and all of `src/`, targeting
the supported Python 3.11 bootstrap floor. It checks annotated arguments, returns,
record fields and local values, including bodies without complete annotations.
Unannotated locals may change type across control-flow paths. Reused annotated
locals have one declaration per function. There are no whole-module ignores or
disabled error categories; the one local argument exception documents a terminating
call through an untyped receiver and is checked for obsolescence.

This is an incremental check, not strict typing: the generic `gen_*` operations
intentionally leave `self` unannotated for self-hosted specialization, so accesses
through that receiver remain unchecked. Keep the one-way component dependencies
described in [`src/README.md`](../src/README.md); do not add runtime imports of `Gen`
just for mypy. The initial gate excludes development tools, vendored/ported modules,
test programs (many intentionally invalid), and `runtime.py`'s compiler-only `_rt`
intrinsics. It does not replace bootstrap, IR parity or runtime verification.

On `main` and manual dispatch, the [Installation workflow](../.github/workflows/install.yml)
builds on Ubuntu x86-64/ARM64 and macOS ARM64, then runs hosted/native JIT/AOT
installation smoke (`tools/install_smoke.py`). Each job builds the whole bootstrap and
checks both fixed points within its 15 minutes. Both Linux smoke jobs and the macOS
ARM64 smoke job also check the optional [netio bridge](../examples/netio/README.md)
with the freshly built compiler. All twelve
socket/readiness scenarios and the completion-order pipe drain run against
CPython's stdlib oracle in native JIT/AOT and both GC-stress modes. Linux also
runs the same scenarios with the hosted compiler, every netio harness test,
the CPython smoke benchmark, and the standalone C ownership probe with ASan,
UBSan and leak detection. These Linux checks run in Installation
rather than Lint so Lint retains its 15-minute bound. Netio probe steps have a
five-minute limit and retain JSON reports for seven days, including failed or
incomplete runs; only reports with `result: pass` and all expected modes
establish successful validation. The three primary platforms also install the
compiler with pip and uv from the exact GitHub commit and verify JIT/AOT outside the checkout
(`tools/compiler_install_smoke.py`). The [Packages workflow](../.github/workflows/packages.yml)
builds the example and ports source wheels and runs them under CPython, JIT and AOT
(`tools/package_smoke.py`) on `main` and manual dispatch. Full CI's separate qualification
job runs release unit tests and native archive smoke after the O0 bootstrap comparison,
using the original verified O2 compiler for the archive. Distribution checks stay outside
PRs; both Linux architectures retain full FFI, stack, ABI, JIT-runner and cache coverage
in the main/manual verification matrix. The
[Release workflow](../.github/workflows/release.yml) reserves its full archive/container matrix
for tags and release dispatch; publishing requires CI, Installation, Lint and Packages on the exact release commit
([releases](releasing.md)).

The [Coverage workflow](../.github/workflows/coverage.yml) runs apart from PR CI, daily, manually
and on relevant `main` pushes; no check requires it; [reading coverage](#reading-coverage) describes it. So
does the [Variants workflow](../.github/workflows/variants.yml), which
[configuration variants](#configuration-variants) describes, and the
[Python versions workflow](../.github/workflows/python-versions.yml), which
[other CPython versions](#other-cpython-versions) describes. The
[Wasm corpus workflow](../.github/workflows/wasm-corpus.yml) runs daily and manually, and no check
requires it either: six shards compare every program in both Wasm modes with
[the known differences](../wasm/README.md#checking-the-whole-corpus), where PR CI builds a few dozen,
and fail on a program that the direct emitter refuses.

The [LLVM toolchain workflow](../.github/workflows/llvm-toolchain.yml) runs only when a person
dispatches it, apart from PR CI; no check requires it. Compiling LLVM and clang
takes about two CPU-hours, so for each of x86-64 and ARM64 one job compiles LLVM's table
generators, six each compile one slice of the object files and another links, checks and packs
them: each stays within the job
limit, and a run whose compile commands are an earlier run's takes the objects from its cache
([minimal LLVM toolchain](llvm-toolchain.md#build)). Given a revision on `main`, it
[publishes the archives](llvm-toolchain.md#publish) as the assets of one release.

Every job, including release jobs, has a time limit of at most 15 minutes. Release preparation
waits at most ten minutes for its exact-commit CI evidence. Expensive new checks must fit the
existing PR budget or run in the full matrix; keep the job and time ceilings unchanged.

Lint also runs the optional [communication buffer/completion probe](../examples/comm/README.md)
with the hosted compiler, JIT/AOT, GC stress and a sanitized standalone C probe.

The [manylinux workflow](../.github/workflows/manylinux.yml) also runs apart from PR CI;
[older glibc](#older-glibc) describes it.

Contributions use the [contribution-rights policy](../CONTRIBUTING.md#contribution-rights);
no workflow certifies or records them. No workflow uses `pull_request_target`, which
GitHub [blocks by default](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/)
in public repositories from 2 December 2026 (`test_workflow_limits.py` keeps it out).
The [submission workflow](../.github/workflows/submissions.yml) runs on `pull_request`
with a read-only token for both same-repository and fork PRs; its job's `Submission format`
check is the result. The separate [issue workflow](../.github/workflows/issue-submissions.yml)
runs default-branch code with permission to update issue labels. Their concurrency groups
are distinct from the retired workflow so migration runs cannot cancel its status update.
The legacy DCO workflow uses `pull_request` and always skips, preserving its existing
required check name without certifying contributions.

## Lessons from reviewed changes

Each row pairs a failure that review caught with the rule that prevents it. The links are
evidence, not claims about today's open work.

| Failure pattern | Rule to carry forward |
|---|---|
| Another `iter()` masked a missing iterator helper ([#633](https://github.com/den-run-ai/pystachy/pull/633)) | Keep dependency regressions in separate programs; test all annotation spellings. |
| Inferring `Any` erased concrete generator channels ([#633](https://github.com/den-run-ai/pystachy/pull/633)) | Preserve yield/send/return contracts independently. `Any` specializes concrete types; it adds dynamically typed storage only in modules that opt in to [dynamic `Any`](dynamic-any.md). |
| An unresolved empty-container allocation could serve pointer-bearing callers ([#603](https://github.com/den-run-ai/pystachy/pull/603)) | Mark storage pointer-free only after representation is proven; test copy, growth, clear/refill and shared template results under GC. |
| A lazily created global needed an explicit collector root ([#602](https://github.com/den-run-ai/pystachy/pull/602)) | Test survival after caller references disappear, including aliases and extension initialization. |
| A C `float` declared as `double` compiled but returned zeros ([#609](https://github.com/den-run-ai/pystachy/pull/609)) | Verify ABI widths, mutation, aliasing and pointer lifetime with real C calls; twin parity alone cannot establish ABI correctness. |
| A malformed view could make BLAS write past its buffer, under green CI ([#647](https://github.com/den-run-ai/pystachy/pull/647)) | Validate strides, offset, reachable storage and output length before a native write; reproduce suspected overruns with a spy, not a real write. |
| Tuple repetition first divided by zero, then missed byte-size overflow ([#761](https://github.com/den-run-ai/pystachy/pull/761)) | Handle empty/zero/negative cases before division; check element width and header overhead before multiplication/allocation, not just the element count. |
| AOT `-O2` rewrote constant-exponent `pow` and changed last digits ([#656](https://github.com/den-run-ai/pystachy/issues/656)) | Read floating-point inputs at run time (`NAME.in`, `sys.argv`) and compare exact output in both modes. |
| Import counts barely changed after real feature fixes ([#635](https://github.com/den-run-ai/pystachy/pull/635)) | Record the next blocker and functional API delta; one removed blocker does not establish whole-package support. |
| Cancelled runs retained queued final jobs ([#643](https://github.com/den-run-ai/pystachy/pull/643)) | Inspect run/job state and concurrency; a skipped summary is not successful verification. |
| "This PR does not close #4" closed #4 on merge ([#168](https://github.com/den-run-ai/pystachy/pull/168)) | GitHub acts on closing keywords even when negated, in PR bodies and commit messages; write `Refs #N`. |
