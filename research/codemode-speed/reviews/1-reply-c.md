# Review of design_q1: faster per-snippet compiles in the Wasm-hosted compiler

Reviewer with code access. Repository: `/home/user/pystachy-main` at `35a456d5b`.
All `file:line` references are to that commit (`git show 35a456d5b:PATH`), and the
binaries I timed were built from it. During the review another session committed
`8a0e49420` there (`runtime.c` and `wasm/README.md` only: `GC_MIN` 16 -> 32 MiB for the
Wasm build), which shifts `runtime.c` lines after 245 by five.

## TL;DR

1. The profile in the request describes `import json`. For `re` and `logging` the cost
   sits elsewhere: the Wasm backend is about half of the compile, and one analysis in
   it (guest roots) is a fifth to a quarter of the whole compile. Collection is 19% (`re`)
   and 35% (`logging`) of the native compile.
2. Rank first the work whose correctness has a cheap, exact oracle: backend and
   allocation fixes that must leave every emitted module byte-for-byte as before (C,
   plus a missing direction, "allocation volume"). Snapshots of parse results (A) and
   typing memos (D) have weak oracles and a low ceiling.
3. Syntax trees are mutated at three stages, so they cannot be shared between compiles
   without a copy. Parse results also embed load-order-dependent numbers.
4. My estimate of everything identified: about 30 ms (`json`), 240 ms (`re`), 750 ms
   (`logging`) in the Wasm build. The stated goals need roughly another 1.5x that I
   cannot source from A-G without restructuring of E's kind. Estimates, not measurements.

## What I measured

Read-only runs of the already built native tool `build/wasm/wasm_from_source` (same
sources as the Wasm compiler), source on stdin, module to `/dev/null`, with
`PYSTACHY_TIMING=1` (`utils.py:71-79`; phases at `driver.py:353,436`,
`program.py:2477,3218`, `pipeline.py:175,197,228`) and `PYSTACHY_GC=stats`. Minimum of
5-8 runs on a shared 4-core machine; treat as +-10%. "Backend" is `program.attempt`
minus the frontend phases (conversion in `tools/wasm_from_source.py` plus `Emitter.module`).

| Native, ms | `import json` | `import re` | `import logging` |
|---|---|---|---|
| lib files / lines read | 2 / 868 | 8 / 5,233 | 28 / 17,477 |
| load | 8.4 (44%) | 55 (22%) | 131 (15%) |
| prepare | 3.0 | 29 | 52 |
| discover (all body typing, dry runs included) | 2.9 (15%) | 45 (18%) | 183 (20%) |
| analysis + optimize + finalize | 0.5 | 18 | 37 |
| backend | 4.2 (23%) | 116-125 (47-49%) | 495-500 (55%) |
| whole attempt | 18-19 | 237-252 | 870-910 |
| backend with `WASM_GUEST_ROOTS=0` | 3.0 | 72 | 265-274 |
| collections / collection time | 0 / 0 | 7 / 46 ms | 19 / 316 ms |
| collections with `WASM_GUEST_ROOTS=0` | 0 | 5 / 36 ms | 13 / 163 ms |
| heap peak | 15.6 MiB | 71 MiB | 166 MiB |

- One attempt each: no inference restart (`Rejoin`) for these snippets.
- Cost is close to linear in library lines: 21, 47 and 50 microseconds per line. The
  goals equal about a 3x throughput gain everywhere.
- `WASM_GUEST_ROOTS=0` changes the output, so it is only a bound: the guest-root
  analysis and its frames cost about 45 ms of `re` (19%) and 225 ms of `logging` (25%),
  much of it as collections of what it allocates.
- Start-up: the native process takes 2.2 ms to reach `main` and exit, against 1.1 ms for
  `/bin/true`; heap after static initialization is at most 3.5 MiB. A one-line compile is
  0.6 ms of compiler work. So most of code mode's 6-7.5 ms tool call is not compiling.
- `wasm/README.md:192-195` gives the Wasm build's allocation without collecting:
  70 MiB (`json`), 534 MiB (`re`), 2,126 MiB (`logging`). The other session's commit
  (`8a0e49420`, `runtime.c`) measures collection at 0.17 s of a 0.51 s `re` compile in the
  Wasm build with the 16 MiB window, 0.12 s of 0.43 s with 32 MiB.

Not measured: anything in the Wasm build itself, the share of lexing and parsing within
load, the share of dry runs within discover, how often a function is emitted twice.

## The four code checks

### 1. State that would make a parse cache or snapshot change the output

Order-dependent numbers baked into parse results:

- File index in every node. `Loader.parse` takes `k = len(FILES)` and parses with first
  line `k * LINES + 1` (`loader.py:3226-3229`, `diagnostics.py:9`); the main program is
  file 0 (`loader.py:2817`). The index reaches the module: `m.files` is `FILES` in load
  order and each `Inst.line` carries it (`tools/wasm_from_source.py:129,29`).
- A global lambda counter. `LAMBDAS[0] += 1` names each lambda `#N`
  (`parser.py:1586-1587`, `syntax.py:324`). The main program parses first, so one user
  lambda renumbers every library lambda.
- Absolute lines inside names and tables: match lowering's `__pys_match_item_{line}.{n}`
  (`patterns.py:140-227`), and `ORDERED`, `LOCALWHY`, `NESTED`, `ENUMCLASSES`, `INTSPANS`
  keyed by line (`loader.py:421,719,753,839-841,2127,3197-3205`), filled by passes that
  `Loader.parse` runs right after parsing (`loader.py:3230-3249`).
- Per-file opt-ins by index: `DYNFILES`, `STATICFILES`, `INTFILES` depend on the file's
  pragmas, `PYSTACHY_OPT_IN` and fallback retries (`loader.py:3289-3302`); the parser's
  `exact_ints` and `libprims` depend on them and on the path (`loader.py:3304-3312`).
- Loading is whole-program: `Loader.program` clears and rebuilds the file-index tables
  (`loader.py:2799-2815`), decides helper modules from scans of every module body
  (`loader.py:2868-2912`) and reorders `self.order`. A loaded library is not a prefix of
  a larger load.

State that is safe:

- No identity hashing: no `id()` and no container keyed by a compiler object in
  `src/pystachy_compiler`, `wasm/tir_wasm.py` or `tools/wasm_from_source.py`. Sets hash
  ints and strs by value, unseeded (`runtime.c:2669-2674`). Output depends on the order of
  operations, not on addresses or collection timing; `wasm/test_codemode.mjs:359-364`
  already compares a collector-stressed Wasm compile with the native module.
- `syntax.SHARED` and the `ir.*` name memos are pure functions of their keys
  (`tools/compiler_state_globals.py:112-130`).
- Function, class, constant, import and type numbering is per `Gen` and per `Emitter`
  (`pipeline.py:150-152`, `tir_wasm.py:1437-1442,1773-1774,3528-3541`): a snapshot taken
  before a compile does not touch it.

State that breaks a persistent instance (F, D's "reactor"): `specs.GLUE`
(`loader.py:3190-3193`, read at `5876,6009`) and `specs.SPECSHOW` are "currently retained
across restarts" (`tools/compiler_state_globals.py:105-106`); `prefer_program_ffi` deletes
`MODULES["ffi"]` for the process (`driver.py:1157-1161`). A later snippet with a module
named like a glue module would get a rejection it does not get today.

I found the byte comparison of the two builds only for two programs
(`wasm/test_codemode.mjs:359-364`); the test at `302-329` compares only backend,
refusal and program output. If the corpus-wide check lives elsewhere, A must be wired to it.

### 2. Are syntax trees mutated after parsing? Yes, at three stages

- The loader rewrites in place and unlogged: about 200 direct writes in `loader.py`
  (for example `2860`, `3176`, `3261`). `load` drops its cache entry because "m rewrites
  its tree" (`loader.py:3168`).
- Each attempt writes through logged setters (84 call sites of `put_kids`, `put_kid`,
  `add_kid`, `put_kind`, `put_s`, `put_chk`, `put_mchk`, `put_memo`; `syntax.py:83-125`),
  undone between attempts (`syntax.py:131-161`, `driver.py:440-450`). Dry runs write too
  (`dynamic.py:7162`).
- Code mode's backend destroys the trees, unlogged, to save memory: `release_tree`
  (`tools/wasm_from_source.py:89-94,111-117`), with a guard against a restart afterwards
  (`185-197`).

So a tree can be used by one load. A cache must hold a pristine copy and clone it per
load, including each reload inside one compile (`driver.py:224-237,347-355`).

### 3. Dry typing: how much is repeated, is a memo plausible

- `gen_dry` compiles the expression for real into blocks it drops
  (`variables.py:1887-1923`). It restores only `blk`, `fn.blocks`, `fn.loops`, `cur`,
  `term`, `line` and attribute-path facts. It does not restore the value counter
  (`emission.py:264-270`), and specializations, constants and type refinements that the
  run causes are kept on purpose (`variables.py:958-962`: "typing e may have typed name:
  a function it compiled assigns it").
- 71 call sites in 13 modules. Most type one expression ahead of its statement; the
  repeated work is that expression, not the function bodies it reaches (those are
  compiled once and kept). The known blow-up, nested displays, already has a
  per-statement memo that applies only inside a dry run and checks narrowing
  (`expressions.py:1160-1167`, `dynamic.py:7136-7164`).
- Ceiling: discover, which is all body typing, is 15-21% of the native compile. Dry
  repetition is a fraction of that. I would expect under 10% of a compile.

### 4. The emitter: super-linear or wasteful

Ordered by what I expect to matter:

1. `spill_sets` (`tir_wasm.py:1982-2069`): for every call that may collect it sorts the
   whole live set (`2051`), walks base chains, and deduplicates with `name not in i.keep`
   on a list (`2060`); every call keeps its own list until the function is emitted. Cost
   and memory are calls x live values. The source says so: "47 MiB in all for re's
   sre_match" (`2041`). `spill` then scans a list again per call (`1945`).
2. Two separate liveness fixpoints per emission over sets of ints: `spill_sets` and
   `register_colors` -> `live_after_blocks` (`203-231`, `269-275`). `solve_liveness`
   rescans each successor's whole `live_in` every round, with no worklist (`245-261`).
3. `function` emits a function twice whenever a kept value is defined later in block
   order (`2207-2218`): both fixpoints, structuring, emission and colouring again.
4. Interference graph as `dict[int, set[int]]`, built by iterating the whole live set per
   definition (`289,297`, `329-336`): quadratic time and memory on long functions.
   Colouring scans `colors[wt]` linearly per value (`317`).
5. A second IR is built from the first (`tools/wasm_from_source.py:21-45,161-169`): per
   instruction `OPS[i.op].split("|")[4].split()` (`32`), a formatted `%t{n}` per result
   (`24`) although `ir.tmpname` memoizes them, ints turned into strings (`42`) that the
   emitter parses back with `int(...)` up to four times per runtime call
   (`tir_wasm.py:1887`, called from `1806,1870,2094,2774`, and `2776,2855`). The source puts
   the copy at 36 MiB for `logging` (`tools/wasm_from_source.py:100-102`).
6. Local renumbering copies the body with one slice per `local.get`/`set` and keeps a
   tuple per site (`1926`, `2301-2308`).
7. String-keyed work per operand: `self.locals[v]`, `wasm_type(ll)` comparisons
   (`808-816`), `startswith` tests and `int(v)` in `push` (`2122-2199`); `operation`
   is an if-chain of about 40 string comparisons (`2734-3110`).
8. Small: `alloc_import` re-parses the module's `opts` per allocation instruction
   (`1882-1883`); `move_phis` calls `targets.index` per phi per edge (`2603`).

None of these needs a change to the emitted bytes.

## Answers

### Q1. Ranking by speedup per unit of risk

| Rank | Direction | Expected gain | Risk |
|---|---|---|---|
| 1 | C, restricted to work that leaves every module's bytes unchanged, plus a missing direction H: allocation volume and collection (backend first, then frontend, by per-phase byte counts) | `logging` 25-35%, `re` 20-25%, `json` 5-15% | Low: before/after `cmp` of every emitted module is an exact oracle |
| 2 | F, build level only: `-O3`, `wasm-opt`, PGO | 5-15%, unmeasured | None for output; size |
| 3 | A0: snapshot after static initialization only, and trim the host path (`wasm/codemode.mjs:48-64` makes a temp directory, three opens and a read-back per compile) | about 2 ms per compile: a third of a tool call, 4% of `json` | Low if environment-derived state is re-read |
| 4 | G | Only repeated snippets | Key completeness: the Node host reads modules from `cwd` |
| 5 | A1: pristine parse trees in the image | At most the lex+parse share: 13% of `json` by the request's profile, less for `re`, `logging` | High: position dependence (check 1), clone per load, collector support, image size |
| 6 | B | Same ceiling as A1 | High: about 25 loader passes walk every body, and some decide what else is loaded (`loader.py:2868-2912`) |
| 7 | D | Under 10% | High, and `AGENTS.md` records the history (#767, #781) |
| 8 | E, general form | - | Reject |
| - | F's persistent instance | Small over A0 | Reject for now: `GLUE`, `SPECSHOW`, `MODULES` leak between compiles |

Also missing from the list:

- A collection window that is larger only for the first collection. `gc_limit` becomes
  `max(live, gc_min)` after each collection (`runtime.c:709` at `35a456d5b`), so a 32 MiB first window
  spares small compiles their only collection, while later windows stay at 16 MiB and
  the `re` peak, which comes late, stays near 64 MiB. Worth testing against the plain
  32 MiB change of `8a0e49420` (82 MiB peak for `re`).
- The emitted module's own `WebAssembly.compile` (`wasm/codemode.mjs:94`,
  `wasm/web.mjs:138`) is inside "compile" as a caller sees it. Measure it separately.
- The library's import closure: `logging` reads 28 files and 17,477 lines at module level
  (`lib/logging/__init__.py:34-57`), and an import inside a function of a module the
  program does not import at module level is rejected (`loader.py:2851`), so it cannot be
  deferred today.

### Q2. Biggest risk to byte-identical output

A: parse results are not position independent. File index, lambda ordinal, names and
tables keyed by absolute line all depend on what was loaded before (check 1), and the
main program always comes first. A cached tree relocated by a walk must find every such
place, and a missed one changes bytes only for some import orders. Design around it in
two steps. First remove the dependence in both builds, as its own change checked with
`make irsame`: a per-file lambda counter, and either fixed file indices for `lib/` or a
single relocation routine that owns all line-keyed state. Then cache only what the lexer
and parser produce (`parse_source`), keyed by content hash, `exact_ints` and `libprims`,
clone per load, and replay `pragma_warnings`. The native build has no cache, so the
Wasm-versus-native comparison is the oracle, provided the corpus adds: imports in both
orders, a user lambda before a library import, `PYSTACHY_OPT_IN`, a handlers reload, a
fallback retry, and a user module that shadows a library module.

D: a dry run is not pure. Skipping one skips the specializations, constants, refinements,
errors and restarts it would have caused, which changes function and data order and can
change which program is accepted. Keep the existing rule: a memo may answer only inside
an enclosing dry run, per statement, with the narrowing state in its key. Do not memoize
across statements, functions or compiles; nothing tracks what a typing result read.

### Q3. Snapshot mechanics for this module

Facts from `build/wasm/wasm_from_source.wasm`: one mutable global (`__stack_pointer`,
12,377,904), memory minimum 189 pages with no maximum, a fixed table of 41 entries, data
of 0.8 MB in two segments, exports `memory`, `_start`, `pys_wasi_memory_cap`.

1. A snapshot needs an empty Wasm stack, and the compiler is a command whose static
   initialization runs inside `main`. Add an exported initializer that runs the
   constructors, `gc_init` and the module initializers and returns, and make `_start`
   skip them when a flag in memory is set.
2. Run it with no arguments, environment or preopens. Before the snapshot: one full
   collection, zero the dead stack below `__stack_pointer`, reset `gc_allocd`.
3. Save memory as active segments with zero runs skipped, the global's value, and set the
   memory minimum to the size at the snapshot: `sbrk` derives the heap end from
   `memory.size` (`wasm/wasi_stubs.c:109-123`), so malloc's state stays consistent. The
   table is not written at run time. The host keeps calling `pys_wasi_memory_cap` first.
4. Pitfall: state read from the environment is frozen. `gc_init` reads `PYSTACHY_GC`,
   `PYSTACHY_GC_STRESS`, `PYSTACHY_GC_MIN` (`runtime.c:975-999`) and wasi-libc caches
   `environ` and preopens. Re-run that part at resume, or stress tests and
   `compilerEnv` settings silently stop applying. No compiler module reads the
   environment at import (I searched module-level code).
5. Run the snapshot after `spill_roots.py` (`wasm/build.sh:164`).

Cost: V8 has no copy-on-write for Wasm memories; active segments are copied at each
instantiation and every touched page faults. For the 2-3.5 MiB image of A0 that is well
under 1 ms. For a 30-60 MiB image of common parse trees (the source puts `logging`'s
trees at 32 MiB, `tools/wasm_from_source.py:100-102`) I estimate 5-20 ms per compile, paid
by every snippet: more than the roughly 7 ms of parsing it saves `json`, and a regression
for tool calls. A1 is only net positive with one passive segment per library module at a
fixed address, copied with `memory.init` on import, and a collector region that is never
marked or swept. Restoring a persistent instance in place saves the page faults but must
also zero whatever the previous compile grew (up to 256 MiB), and memory never shrinks:
not better than a fresh instance for small images. All of these are estimates: measure
instantiation time against image size in Node, Chrome, Firefox and Safari first.

### Q4. E

Reject the general form. A library function's typed IR depends on callers' argument
types, on user subclasses (layouts, dispatch tables), on joins that widen library
globals, on opt-ins, and on program-wide numbering; no interface file captures that, and
a mismatch is a silent miscompile.

A sound restricted form exists: move an engine behind the runtime's fixed ABI, as
`runtime.py` already is (`driver.py:453-470`), which is CPython's own split (`_sre`,
`_json` in C). It is a port per library, not a mechanism. `lib/re/_sre.py` uses generic
classes compiled twice (`State[_S]`, `lib/re/_sre.py:274-335`), while runtime mode holds
only functions. It grows `runtime.wasm` for every program, and it does nothing for
`logging`, whose cost is 28 modules of ordinary classes that users subclass. Consider it
for `re` only if rank 1-3 leave `re` far from its goal.

### Q5. First milestone

Milestone 1: measure in the Wasm build, then make the backend and its allocation cheap
without changing one output byte.

Step 0, instrumentation (no behavior change):

- `PYSTACHY_TIMING` in the Wasm build, with backend sub-phases: conversion; module
  passes; per function `spill_sets`, structure and emission, colouring; count of second
  emissions.
- Bytes allocated per phase (`gc_allocd` at phase boundaries) and `PYSTACHY_GC=stats`.
- A timer around `parse_source` (lex+parse alone) and around outermost dry runs.
- Host split: instantiate, static initialization to `main`, compile, output
  `WebAssembly.compile`, host file work.
- Report tool call, `json`, `re`, `logging`, native and Wasm, as ms and as microseconds
  per library line.

Numbers that decide each direction:

| Direction | Go if | Kill if |
|---|---|---|
| C + H | Backend plus its collections is at least 35% of `re` and `logging` in Wasm (native: 47-55%) | Below 20% |
| A0 | Static initialization is at least 2 ms in Wasm | Below 1 ms: trim the host path instead |
| A1 | Lex+parse minus a measured clone walk is at least 15% of `json` and 8% of `re`, and per-module image copy is under 1 ms per MiB | Otherwise |
| D | Outermost dry time is at least 25% of discover | Otherwise (under 5% of a compile) |
| F | `-O3`, `wasm-opt -O3` or PGO gives at least 7% for at most 10% more download | Otherwise |

Step 1, the work: bitset liveness shared by `spill_sets` and colouring, keep lists
computed per block at emission instead of stored per call, no per-instruction string
splitting or int-to-string round trips, a pre-pass in place of the second emission if it
is frequent. Acceptance: every module of the Wasm corpus (`tests/run.sh` `wasm-tir` mode)
and the four snippets identical byte for byte before and after, in both builds; backend
time halved; `logging` allocation under 1 GiB; no rise in peak memory.

Expected after milestone 1, as estimates: `re` about 330 ms and `logging` about 1.0 s in
the Wasm build, `json` about 45 ms. With F, A0 and A1 on top: about 30, 240 and 750 ms.
The goals (20, 150, 500) then still need about 1.5x, which is a throughput problem across
the whole frontend, or a change to what an import drags in.
