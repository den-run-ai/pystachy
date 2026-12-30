# Development tools

Run these commands from the repository root. Follow the
[development setup](../docs/install.md#python-and-development-tools-with-uv)
for the pinned Python and LLVM versions; `tools/setup.sh --check` checks the
basic build prerequisites. The [testing guide](../docs/testing.md) describes
which checks each kind of change needs.

## Choose a tool by task

| Task | Entry point | What it establishes |
|---|---|---|
| Check source hygiene and compiler unit tests | `make check-fast` | Python lint/type checks, repository hygiene, relative Markdown links and anchors ([check_doc_links.py](check_doc_links.py)) and selected fast compiler tests. |
| Run adapted pytest tests natively | [pytest_native.py](pytest_native.py) | Static collection, generated typed fixtures/tests and independent original-pytest phase comparison; see the [bounded source contract](../docs/pytest-native.md). |
| Check shared example and benchmark assertions | [pytest_native_suites.py](pytest_native_suites.py) | Explicit independent suites with isolated imports, original pytest comparison and complete case execution; `make test-pytest-workloads` runs JIT/AOT. |
| Qualify original upstream test methods | [pytest_native_upstream.py](pytest_native_upstream.py), [pytest_native_json_repair.py](pytest_native_json_repair.py) | Original unittest/pytest cases, exact source and case inventories, adapted pytest, generated CPython and native JIT/AOT must agree. See [upstream selections](../tests/upstream/pytest/README.md). |
| Prove test failures remain failures | [pytest_native_controls.py](pytest_native_controls.py) | Independent seeded success/failure inventory for assertions, aliases, Unicode, numbers, exceptions, fixture cleanup and strict XPASS. Included in `make test-pytest-native`. |
| Verify compiler and runtime changes | `make verify` | The complete verification plan, including bootstrap, native execution and configuration variants. `tests/verify.sh --list` lists its groups. |
| Check the temporary bootstrap tier | `python3 tools/check_bootstrap_tier.py build/ci-bootstrap` | Force an O0 temporary/O2 final Make bootstrap and compare all witnesses with a same-checkout verified O2 bundle; preserves the bundle and records diagnostic timings. Use an exclusive checkout. |
| Compare a program with CPython | `make test FILES="tests/programs/AREA/CASE.py"` | JIT/AOT output and status agree with the recorded CPython reference. Use `make test-py` for the hosted compiler. |
| Check other CPython versions | `make python-versions PYTHONS="..."`, [python_versions.sh](python_versions.sh) | Under each interpreter, the hosted compiler's IR equals stage 1's, a corpus sample passes in JIT/AOT, and the FFI passes with its libpython, skipping only what that interpreter cannot run ([other CPython versions](../docs/testing.md#other-cpython-versions)). |
| Check the compiler on glibc 2.28 | [manylinux_check.sh](manylinux_check.sh), in the `manylinux_2_28` image | Bootstrap, glibc symbols of the compiler and of what it builds (`linux_abi.py --max-glibc 2.28`), and corpus areas in JIT/AOT ([older glibc](../docs/testing.md#older-glibc)). |
| Compare compiler revisions | `make irsame REF=<base-sha>` | Corpus LLVM, diagnostics and exit status, with each compiler's own library/runtime inputs. |
| Count the typed-IR check's warnings | [ircheck_census.py](ircheck_census.py) | For each program and pragma variant (plain, `dynamic-any`, `python-int`), whether it compiles without a warning, warns, is rejected or crashes, and the warnings by kind; run it with two `--compiler`s to compare. A warning is a read no proof covers, not a miscompilation. |
| Find what restarts type inference | [inference_restarts.py](inference_restarts.py) | Each whole-program restart's kind, error and joins under the hosted compiler (default: the compiler's own source, which the bootstrap requires to compile in one attempt, [self_compile_once.sh](self_compile_once.sh)). |
| Check that a back-out is complete | [compiler_state_backout.py](compiler_state_backout.py) | Under the hosted compiler, each outermost body backed out as an in-place decline or join backs one out (`Gen.tried_back`), with `--admit [--state]` each admission taken back as `gen_admit_program` takes it back (`gen_admission_back`), or with `--decl [--state]` each completed discover sent back to mark A as the driver's rounds go back (`gen_normal_carry`), and compiled again gives the same IR, messages and status (and state); `--control` must differ, as must `--decl --ungated` where normalizing reads a fact. `--all [--report FILE]` checks every mode against one plain compile, as full CI's `backout-*` groups do. Each compile is forked from a server that has imported the compiler (`--fresh`: a new process). Run it when adding `Gen` state. |
| Check runtime declarations and ABI | `make check-runtime` | Runtime signatures, effects, implementation inventory and recursion through runtime calls. The verification plan also runs native ABI probes. |
| Check retained CPU-buffer failure paths | [check_cpu_buffers.sh](check_cpu_buffers.sh) | Linux CPython-buffer metadata, bounds and allocation cleanup; optional sanitizers and a missing-release negative control. See [the prototype](../bench/cpu_buffers/README.md). |
| Adapt CPU DLPack batches | [pystachy_dlpack.py](pystachy_dlpack.py) | Optional NumPy bridge to retained read-only float64 buffers; [native scoring and lifetime checks](../examples/cpu_dlpack/README.md). |
| Run local executable batches | [application_workers.py](application_workers.py) | Optional CPython coordinator with at most two workers, declared resource admission, deadlines and process-group cleanup. See [local application workers](#local-application-workers). |
| Measure standard-library import coverage | [import_sweep.py](import_sweep.py) | Actual compilation of one import per module; import success does not establish API behavior. |
| List several rejections of one program | [rejection_survey.py](rejection_survey.py) | Rejections of one program in one run, at most one in each function that it reaches, from compiling a scratch copy again after stubbing each rejected function; a stub can cause a later rejection ([limits](../docs/porting.md#survey-a-programs-rejections)). |
| Refresh the top-PyPI inventory | [pypi_inventory.py](pypi_inventory.py) | Resolve ranked releases, scan pinned wheels and replay the same stdlib dependencies against two compiler builds ([method](../tests/upstream/pypi/inventory.md)). |
| Grow the CPython-derived corpus | [cpython_test_methods.py](cpython_test_methods.py) | Extract/triage unittest methods, combine passing methods for `tests/record.sh`, or export an explicitly selected pytest suite with source hashes and an exclusion manifest ([corpus guide](../tests/upstream/core-sweep.md#mechanical-method-extraction-2026-11-02), [pytest bridge](../docs/pytest-native.md)). |
| Verify declared upstream port coverage | `make port-check` | Pinned sources, adaptation diffs and upstream tests of selected ports under CPython. Compiled behavior needs the differential suite separately. |
| Find performance changes | [perf_smoke.py](perf_smoke.py), `make bench-extended` | Checked workload outputs and separate compilation/execution measurements. See [performance](../docs/performance.md) and [kernel controls](../bench/smoke/README.md). |
| Check JIT launch descriptors and signals | `make jitprobe`, [jitfdprobe.py](jitfdprobe.py) | Inherited pipes survive ordinary, `-O0` (`llc`), embedding and cached launches; descriptor tables (also a child's), closed standard streams, inherited SIGINT dispositions, runtime variants and cleanup agree with CPython. |
| Check complete-program reuse | `make test-program-cache`, [program_cache_probe.py](program_cache_probe.py) | Native cache invalidation, fresh execution effects and skipped work; optional complete-launch measurements ([guide](../docs/program-cache.md)). |
| Inspect emitted LLVM | [ir_cost_report.py](ir_cost_report.py) | Static call sites, runtime declarations/definitions and input hashes; static counts do not measure runtime cost. |
| Check reduced LLVM optimizations | [llvm_validation.py](llvm_validation.py) | [Extracted scalar kernels](../docs/llvm-validation.md), structural verification, finite CPython/native agreement, optional llubi path checks and Alive2 refinement. |
| Build or check a minimal LLVM toolchain | [llvm_toolchain.sh](llvm_toolchain.sh) `build`, `fingerprint`, `generators`, `compile` or `check` | The [six tools and one-target libLLVM](../docs/llvm-toolchain.md) the driver runs, from LLVM's pinned release sources; `generators` and `compile` share the compiling among machines, `fingerprint` names a cache of it, and the check runs the driver's steps and reports the C library versions needed. |
| Publish a minimal LLVM toolchain | [llvm_toolchain_release.py](llvm_toolchain_release.py) | The [LLVM toolchain workflow](../docs/llvm-toolchain.md#publish) attaches a built archive to its own GitHub release: a draft until read back, never the latest release, and unchanged once published. |
| Change a typed-IR operation's shape, field names or types, or a type view | [typed_ir_ops.py](typed_ir_ops.py) `--check` or `--write` | The [operation reference](../docs/typed-ir.md#operation-reference) is the table `OPS` holds, with its field names, type classes and views; the verifier reads the same tables. |
| Write or review typed IR as text | [typed_ir_text.py](typed_ir_text.py) `print`, `check`, `json`, `verify`, `compile` or `roundtrip` | A module's or a function's IR as [text](../docs/typed-ir.md#text-form) that parses back unchanged; tests run the verifier or a pass on it, and `verify` holds each function to the `expected-error` its text gives, with the classes its module declares. A module printed from a typed-after snapshot holds what lowering reads: `compile` lowers it to the LLVM the compiler emitted, and `roundtrip` checks that for programs. |
| Check typed-IR shape with Lean | [check_lean_shape.py](check_lean_shape.py) | Counts and fields against the operation table, terminators, labels, single definition and def-before-use on every path, [proved for accepted functions](lean_boundary/SHAPE.md). |
| Inspect typed stages or a compiler diagnostic | [inspect_compiler.py](inspect_compiler.py) | Same-run typed snapshots, pass diffs and structured diagnostics in the [hosted inspection prototype](../docs/compiler-inspection.md). |
| See what each source line compiles to | [annotate_ir.py](annotate_ir.py) | Each line with its typed IR and each instruction's LLVM IR, as text or a page, [like Cython's annotate view](../docs/compiler-inspection.md#annotated-source). |
| Check a dynamic payload's guard | [check_lean_boundary.py](check_lean_boundary.py), `make check-lean-boundary` | A [Lean prototype](lean_boundary/README.md) checks tag guards in a supported fragment of one exported function, or every function of a snapshot (`--all`); its IR normalization and runtime correspondence remain unproved. |
| Check reference-box aliases and tracing edges | [check_lean_alias.py](check_lean_alias.py), `make check-lean-boundary` | Derives the live reference box's stores, scanned allocation and payload offsets from C AST/layout and actual lowering, then proves address/heap-write preservation in Lean. General alias and collector correctness remain outside the theorem. |
| Prove every dynamic payload read and unchecked access of the test corpus | [check_lean_corpus.py](check_lean_corpus.py), `make check-lean-corpus` | Compiles each dynamic-`Any` test program with the hosted compiler and requires Lean to accept every function that reads a payload or has an unchecked list read or dict entry. |
| Keep Lean checks from proving less of the test corpus | [lean_ratchet.py](lean_ratchet.py), `make lean-ratchet` | Runs every check of `make lean-report` on the corpus, a shard of it or a case list, and fails on a function left unproved that [BASELINE.json](lean_boundary/BASELINE.json) does not list for its program, or on a program or check that does not complete; `--update` rewrites programs' entries. A listed function that is now proved is only reported. |
| Check unchecked list reads and dict entries | [check_lean_access.py](check_lean_access.py), `make check-lean-boundary` | A [Lean prototype](lean_boundary/ACCESS.md) proves each `list.load` index within its list's length and each dict or set entry it reads or writes live, in every function of a snapshot; its IR normalization and runtime contracts remain unproved. |
| Check that the collector scans container arrays that may hold pointers | [check_lean_gc.py](check_lean_gc.py), `make check-lean-guards` | A [Lean prototype](lean_boundary/GC.md) proves that no list, dict or set whose array may be atomic reaches a use whose type lets it hold pointers, and that possible pointers are written only into scanned arrays, in every function of a snapshot inspected with `--guard-evidence`; runtime array-kind contracts remain trusted. |
| Check release/install tooling | `make test-install`, [release_smoke.py](release_smoke.py), [release_notes.py](release_notes.py) | Installation unit tests, release-artifact checks and release-note checks and rendering described in the [release guide](../docs/releasing.md); release publication has additional gates. |

For an import survey, use the CPython source directory for your installation:

```sh
python3 tools/import_sweep.py -j 2 --metadata build/import-sweep-meta.json \
  ./pystachy /usr/lib/python3.13 build/import-sweep.json
```

The sweep excludes modules already provided by Pystachy's library and records
first errors. Source-feature counts and historical port-edit categories are not
compatibility tests: compile and execute the API your application uses. See
[measuring coverage](../docs/stdlib.md#measuring-coverage) for overlays, diagnostic
stubs and the limits of each measurement.

The [submission check](check_submission.py) enforces the
[issue/PR format](../CONTRIBUTING.md#issues-and-pull-requests) on titles and bodies
alone; it builds and tests nothing. Its format/API controls run in Lint (`test_submission.py`).

## Local application workers

`application_workers.py` runs explicit argument arrays from a JSON manifest.
Use it for independent local executable jobs. Replace the executable below
with an absolute path and place the input files beside `jobs.json`:

```json
{"version": 1, "jobs": [
  {"key": "first", "argv": ["/absolute/path/to/program"],
   "memory_bytes": 134217728, "input_bytes": 4096, "stdin": "first.txt"},
  {"key": "second", "argv": ["/absolute/path/to/program"],
   "memory_bytes": 134217728, "input_bytes": 4096, "stdin": "second.txt"}
]}
```

```sh
python3 tools/application_workers.py jobs.json --report results.json \
  --jobs 2 --cpus 2 --memory-mib 256 --input-mib 1 --timeout 60
```

The defaults allow one worker and one reserved CPU, a 60-second deadline per
job, 1 GiB of estimated memory, 64 MiB of active/queued input, and 1 MiB of
combined stdout/stderr per job. `--jobs` and `--cpus` cannot exceed two;
`--timeout` must be finite, positive and at most 900 seconds. The output limit
must remain positive. Output sizes are polled, so a fast writer can exceed the
limit before cancellation; cleanup reads and captured prefixes remain bounded.
Deadlines run from supervisor launch until the coordinator observes completion
of the whole job tree; delayed observation fails closed. Startup waits continue
checking existing jobs' deadlines and output limits. Each startup handshake is
also bounded by the smaller of the job deadline and five seconds.

Each job reserves `cpu` (default one), `memory_bytes` and `input_bytes` (default
zero) for its whole child tree. Memory is an admission estimate, not an enforced
RSS limit. Keep inputs stable while jobs run and include all their bytes in the
reservation; the tool checks the size of `stdin` files. Input and `cwd` paths
are relative to the manifest, with its directory as the default working
directory. An optional `env` object adds string environment values. Standard
BLAS/OpenMP thread settings are capped to the job's CPU reservation; other
programs must honor that reservation themselves. The manifest is limited to
1 MiB and 10,000 jobs; the scheduler prefetches only one waiting descriptor.

Run the Linux coordinator in its own main thread, with no pre-existing children
and the default SIGCHLD handler. Each job starts a small CPython supervisor in
the same process group; children must remain in that group and must not daemonize.
The supervisor adopts orphaned descendants and keeps the job's reservations,
deadline and output limit active until every descendant has been reaped. Leader
exit alone never releases resources or finalizes output.

On an observed failure, timeout, output overflow or signal, the coordinator stops
queued work. Cleanup repeatedly terminates and reaps children until the kernel
confirms none remain, including children forked during shutdown. If a supervisor
dies, the coordinator adopts and cleans its children and reports failure. Caller
signal handlers and the previous subreaper setting are restored afterward.
The report retains submission order,
exit status, output sizes/hashes, bounded text and timing; `complete` is false
on failure. Reports cannot replace the manifest, declared stdin files or
executables. They are published atomically in an existing parent directory.

The reusable lifecycle is in [process_workers.py](process_workers.py). Its
scope belongs in a dedicated coordinator's main thread; the CLI supplies its
resource budget and rejects failed results before resuming queued work.
The supervisor in [process_worker_child.py](process_worker_child.py) adds one
small CPython process per admitted job; CPU measurements include its overhead.
`python3 -m unittest discover -s tools -p 'test_process_worker*.py'` checks
admission, output limits, report publication, launch races and descendant
cleanup without LLVM. Other operating systems are rejected before work starts.

## Focused checks and measurements

The remaining tools support narrower contracts: runtime allocation/GC probes,
regex bounds and parity, JSON parity, dynamic `Any` and promoting-integer
acceptance, compiler-state ownership, and library-port checks. Their docstrings
and the corresponding Makefile targets describe inputs and scope. Many manual
tools remain useful even when they are not part of the default CI matrix.

Keep benchmark drivers beside their reproduction instructions. The runtime
microbenchmarks in [rtbench/](rtbench/) compare two compiler revisions using
[rtbench.py](rtbench.py); regex, textwrap and cache drivers are documented in
[caching](../docs/caching.md). Run correctness checks before comparing timings,
and record the compiler revision, toolchain, workload and configuration.

Add reusable checks here and register their tests in the appropriate CI target.
Keep one-off evaluation output outside the source tree. Remove tools whose model
no longer matches the compiler, update their callers and documentation together,
and retain the old implementation in Git history.
