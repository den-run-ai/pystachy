# Native program cache

The Linux native CLI reuses complete programs by default across `pystachy run` launches.
A valid hit skips parsing, inference, LLVM optimization and machine-code
generation. The program still starts afresh: imports, definitions, input reads,
output and other effects run on every launch.

## Use it

Build the native compiler, then run a program normally:

```sh
./pystachy run example.py argument
./pystachy run example.py another-argument
```

The second launch can reuse the executable even when arguments, stdin or the
program's ordinary environment change. Add `PYSTACHY_PROGRAM_CACHE_TRACE=1` to
print `miss`, `frontend`, `stored`, `hit` or a bypass reason to stderr. Leave the
trace unset for ordinary execution. `PYSTACHY_PROGRAM_CACHE=0` disables the
program cache. Unset, empty and `1` enable it where supported.

The cache supports **Linux, a native compiler invoked by its path, the standard
Clang/GNU linker toolchain, and the default ORC JIT configuration**. It bypasses the cache for hosted compilation,
`-O0` JIT code generation, custom C flags or build environments, compiler diagnostics, CPython
embedding and external native libraries, and for a compilation that warns (such as of a misspelt
[pragma](language.md#pragmas)), so that every run repeats the warning. `build`, `ext`, `ir`, `check` and `rt`
retain their existing behavior. Unsupported or uninspectable toolchain layouts,
custom Clang configuration files and undeclared shell wrappers also bypass it.

## What is reused

A miss runs the ordinary JIT IR passes, then compiles their output to machine
code with further LLVM IR passes disabled. It links that object with the normal
JIT runtime object. This keeps the JIT's inlining and allocation decisions;
ordinary AOT builds use a separate whole-program optimization pipeline.

The final executable is cached. Hits do not load bitcode into the JIT runner or `lli`.
Linking also preserves native constructor execution, which cannot be assumed when handing an
object alone to `lli`. Program arguments, standard streams, status, signals and
`PYSTACHY_GC_STRESS_PROGRAM` are applied to each fresh execution.

## Invalidation

| Input | Check |
|---|---|
| Main program and imported Python files | Hash the text actually consumed, and reread it on every hit. Size and mtime alone never validate source. |
| Import resolution | Replay positive and negative file/package/namespace probes, including each candidate's kind (directory, regular file, other file or missing) and resolved path. A new shadowing module, or a namespace directory replaced by a file, invalidates the entry. |
| Compiler, runtime and LLVM | Record resolved files, content hashes and size/mtime/ctime snapshots. Settled unchanged static files can reuse their hashes. |
| Default native toolchain | Hash consumed C headers, shared libraries and GNU linker's CRT/library/script inputs. Snapshot existing and absent header, GCC, linker, loader and Clang configuration search candidates. |
| Compilation choices | Include source spelling, working directory, import paths, CPU features and the [settings](#settings) compilation reads. |
| Additional generated/tool inputs | Declare files with the colon-separated `PYSTACHY_PROGRAM_CACHE_INPUTS` setting. Generated Python modules already participate as source inputs. |

Conflicting reads during inference retries, or changed dependencies before
publication, prevent publication. Static timestamps must have settled before a
memoized hash can be reused. A same-size edit with its mtime restored still
changes ctime; source checks independently read the contents.

Native validation reads a regular search candidate's kind, size, mtime and ctime
in one metadata operation. A symlink still resolves its path and checks its
target separately. Static-file metadata also comes from one coherent read;
source reads, executable checksums and settled-hash rules remain the same.

The checked toolchain identity also keys the runtime object. A changed header or
search candidate cannot create a new program entry backed by an older runtime.
Large static files use the optional `/usr/bin/sha256sum` fast path; an unavailable
helper falls back to the bounded in-process hash. Native executable checksums
stream bytes directly through the same checksum algorithm. Source contents are always read.

Only a private cache owned by the current user is accepted. Manifests and
executables are checksummed, and complete artifacts are published before their
manifests using atomic renames. Missing, incomplete, corrupt or unusable entries
fall back to compilation. Hashes detect accidental damage; this is not a shared
cache or a defense against someone who can modify the user's compiler and files.

## Settings

A hit must reproduce what an uncached launch would compile, including its errors.
Each environment variable that compilation reads on this path follows one rule.
"Keyed" means the exact value, or its absence: an empty value is neither unset
nor the default (an empty `PYSTACHY_JIT_INLINE` is rejected, for example).

| Rule | Variables |
|---|---|
| Keyed | `PYSTACHY_OPT`, `PYSTACHY_JIT_INLINE`, `PYSTACHY_JIT_OPT`, `PYSTACHY_DEBUG_LINES`, `PYSTACHY_RUNTIME_C_CACHE`, `PYSTACHY_PATH`, `PYSTACHY_PROGRAM_CACHE_INPUTS`; `PATH`, `HOME` and `XDG_CONFIG_HOME`, which select tools and Clang's user configuration |
| Keyed through the directory selected, as spelled and resolved | `PYSTACHY_HOME`; `PYSTACHY_LLVM`, where an empty value searches `PATH` and bypasses the cache |
| Bypass when not empty, otherwise keyed. These add compiler, linker or loader inputs, and tools treat an empty value as set: GNU ld rejects an empty `GNUTARGET` | `CPATH`, `C_INCLUDE_PATH`, `CPLUS_INCLUDE_PATH`, `OBJC_INCLUDE_PATH`, `LIBRARY_PATH`, `COMPILER_PATH`, `GCC_EXEC_PREFIX`, `SDKROOT`, `CCC_OVERRIDE_OPTIONS`, `CLANG_CONFIG_FILE_SYSTEM_DIR`, `CLANG_CONFIG_FILE_USER_DIR`, `LD_PRELOAD`, `LD_LIBRARY_PATH`, `LD_AUDIT`, `LD_RUN_PATH`, `LD_HWCAP_MASK`, `GLIBC_TUNABLES`, `LDEMULATION`, `GNUTARGET` |
| Bypass | `PYSTACHY_CFLAGS`, `PYSTACHY_IRCHECK` or `PYSTACHY_IRFX` when not empty; `PYSTACHY_DYNAMIC_ANY_FALLBACK` when `1` (its warnings come from the frontend); `PYSTACHY_OPT_IN` when not empty; `PYSTACHY_JIT_CODEGEN` other than unset or `2`; `PYSTACHY_PROGRAM_CACHE` other than unset, empty or `1`; `PYSTACHY_LIBPYTHON`, read only for programs that embed CPython, which bypass the cache |
| Read by each execution | `PYSTACHY_GC_STRESS_PROGRAM`, `PYSTACHY_GC`, `PYSTACHY_GC_STRESS`, `PYSTACHY_GC_MIN`, locale variables and the program's own environment. The collector settings also govern the compiler's process without changing its output |
| No effect on the executable | `PYSTACHY_CACHE` (location), `PYSTACHY_PROGRAM_CACHE_TRACE`, `PYSTACHY_TIMING` (the stages this launch ran), `PYSTACHY_PROGRAM_CACHE_LOCK` (internal fallback), `TMPDIR`, `TEMP` and `TMP` (scratch space); `PYSTACHY_AOT_OPT`, `PYSTACHY_PROFILE_GENERATE` and `PYSTACHY_PROFILE_USE` (read by `build` only); `PYSTACHY_JIT_LAUNCHER`, which selects the [JIT runner](internals.md#the-jit-runner) or `lli` where the cache's fallback runs the JIT (a value other than `auto` or `lli` fails before the lookup, as without the cache) |

The remaining variables that LLVM 18's Clang and GNU ld read do not change these
executables: the runtime sources use no date macros for `SOURCE_DATE_EPOCH`, and
`CLANG_NO_DEFAULT_CONFIG` only disables configuration files, whose presence already
bypasses the cache. The others select diagnostics, crash reports, scratch space,
or features and platforms these builds do not use. A new setting that can change
compilation must be keyed or bypass the cache;
`tools/test_cached_run.py` requires this page to name each setting the compiler reads.

## Storage and concurrent launches

Artifacts live in `program-v2` under `PYSTACHY_CACHE` (the checkout default is
`build/`). Retention is limited to **256 program contexts and 256 MiB** of
executables plus manifests. Publication evicts the least recently used inactive
entries and removes superseded executables. The static hash memo has a separate
8 MiB bound. In-flight builds can temporarily require additional staging space.

Kernel locks deduplicate concurrent compilation of the same context. There are
256 permanent lock buckets; unrelated contexts occasionally share a bucket.
Waiting is limited to 30 seconds, then the waiting command compiles normally.
A killed compiler releases its lock automatically. Later accesses reclaim its
incomplete staging, while eviction skips active entries. Each launch executes
the program independently after opening its validated executable. Native lock
acquisition stays in the current process; the kernel closes the lock descriptor
when it executes the already opened program.

The cache is local and private. Tool wrappers must declare all additional inputs
with `PYSTACHY_PROGRAM_CACHE_INPUTS`; the compiler cannot infer arbitrary wrapper
behavior. Cross-user and remote caches are outside this contract.

To clear the cache, first stop Pystachy commands using it, then remove its subtree:

```sh
rm -rf "${PYSTACHY_CACHE:-build}/program-v2"
```

Do not remove lock files while commands are running. The runtime cache is
separate. Installed launchers normally choose a user cache
directory; set `PYSTACHY_CACHE` explicitly when inspecting or cleaning it.

## Validate and measure

```sh
make test-program-cache
python3 tools/program_cache_probe.py --compiler ./pystachy \
  --llvm "$PYSTACHY_LLVM" --benchmark-only --rounds 5 \
  --output build/program-cache-times.json
```

The correctness probe leaves the enable setting unset and checks skipped
frontend/LLVM work, invalidation, setting keys, effects, failure recovery and
concurrent launches. CI runs it after the PR contracts checks, or in each
architecture's runtime-cache job on full runs; manifest, lifecycle, hashing and
toolchain unit tests also run in Lint. The benchmark
checks output before reporting uncached launches, cold program entries, hits and
prebuilt AOT execution. Cold program samples retain the warmed runtime/tool
metadata; first-use toolchain hashing is a separate cost. There are no timing
thresholds in CI. First fills add executable construction and input discovery;
cache validation also costs time. Report those costs separately from hits and
prebuilt AOT execution. Existing compiler/JIT benchmark runners explicitly disable
this cache to keep their compilation measurements comparable.

The [paired cache-hit sample](../bench/results/program-cache-metadata-2026-12-04.json)
measures the unchanged two-module road router from Imre on a three-node graph.
With 8,368 toolchain search candidates and 258 static dependencies, the median
launch fell from 99.8 to 77.9 ms across 15 alternating pairs on one shared
Linux x86-64 host. The stable regression check counts metadata operations:
four to one for an ordinary search candidate, three to one for a static file.
The elapsed times are observations for this workload, not CI thresholds.

To repeat it, extract the Linux x86-64 `v0.8.0-alpha.3` release, build the
candidate checkout, and check out Imre at
`c5e6864ecae47d18ca3159eaf44efbc90569741b`. From the candidate root, run:

```sh
python3 bench/program_cache/compare_hits.py --release "$RELEASE_PREFIX" \
  --candidate . --imre "$IMRE_CHECKOUT" --llvm "$PYSTACHY_LLVM" --pairs 15
```

The driver verifies the two source hashes, uses identical release launchers and
separate private caches, checks each result (status, stdout and stderr), and
checks the hit trace before and after timing. It pins both compilers to the same
CPU and prints the raw per-launch times plus each median.
