# Review of design v1 (q2_full.md), grounded in the code

Checkout `/home/user/pystachy-main` at `8a0e49420`. Measurements below come from the native tool
`build/wasm/wasm_from_source` and `build/wasm/runtime.wasm`, both built from `35a456d5b` (the two
commits differ only in `runtime.c` and `wasm/README.md`). Nothing in the repository was built,
run under make, or edited. Probes (mine, read-only) are in
`/tmp/claude-0/-home-user-pystachy/09d343ea-fbb6-5b52-973d-0a0d913d3548/scratchpad/fable_probe2/tools/`
(`wasm_stats.py`, `rt_collect.py`); the modules they read are in the sibling `out/` directory.
Timings are native, minimum of 5 to 8 runs, about +-10%; none were measured in the Wasm build.

## The finding that reorders the plan

Guest-root spill code is most of what the backend emits. Compiling the same snippet with
`WASM_GUEST_ROOTS=0` (output differs, measurement only):

| Program | code bytes | without guest roots | spill code | share |
|---|---|---|---|---|
| `import re` + one `re.match` | 372,073 | 200,211 | 171,862 | 46% |
| `import logging` + one `logging.warning` | 1,720,241 | 593,812 | 1,126,429 | 65% |

Per function in the `logging` program: `re._sre.sre_match` 284,559 -> 58,995 bytes (two copies),
`re._parse` 150,087 -> 18,946, `re._compile_code` 71,856 -> 11,633. Each frame site writes one
store per kept reference and one clear per slot (`wasm/tir_wasm.py:1934-1979`), so bytes grow as
sites x live references.

Two further facts explain why `logging` is worse than its size suggests:

- 77% of its code is the regex compiler and engine (`re/_sre.py` 898 KB in 82 functions,
  `re/__init__.py` 430 KB in 106; `logging/__init__.py` itself is 137 KB). Bare `import logging`
  already has it: class bodies compile patterns (`lib/logging/__init__.py:532,569,570`,
  `lib/string.py:98`) and import-time code searches with them.
- `logging` opts in to dynamic `Any` (`lib/logging/__init__.py:1`), which makes every module track
  numeric identity (`dynamic.py:165-170`, `utils.py:962-965`, `diagnostics.py:217-219`,
  `docs/dynamic-any.md:1951-1978`). In the static `re` program `sre_match` makes 166 runtime calls,
  about 10 of which can collect and return. In the `logging` program the same function makes 478,
  of which 276 are `pys_dyn_int_box` (allocates when the companion is null, `runtime.c:2780`), and
  every int local has a companion reference to keep. That is the 43 KB -> 285 KB growth.

## 1. Ordering, safety, waste

- **M0 "count emitted functions unreachable from init" will read zero.** Measured on six modules
  (json, re, string, logging and import-only variants): no function lacks both a direct-call chain
  from `init`/start and a table entry. In `logging`, 76 functions (46,889 bytes, 2.7% of code) are
  reachable only through the table. Library functions are already compiled on demand
  (`program.py:3221-3340`, `calls.py:1727-1729`). Replace the counter with: code bytes per source
  file and function, the same with `WASM_GUEST_ROOTS=0`, and frame sites x mean kept references.
- **M1's exit "backend time halved" is not reachable byte-identically for `logging`.** Removing
  guest roots entirely takes its backend from 495-500 ms to 265-274 ms (-46%), and M1 must still
  append the 1.13 MB of spill bytes. State the exit per sub-phase (analysis versus emission).
- **Bitset liveness is byte-safe**: keep lists are built in value-index order
  (`for v in sorted(live)`, `tir_wasm.py:2049-2064`), which a bitset reproduces. The fragile item
  is "avoid second emission": pass 1 discovers `late` names in spill order (`tir_wasm.py:1940-1943`)
  and a pre-pass must assign locals in exactly that order. Count how often it triggers before
  building it.
- **M4 and the M3 snapshot look like waste for `re`/`logging`**: load is 15-22% of the native
  compile, and static initialisation is about 1 ms natively. Keep the stated gates.
- **Re-key the deferred regex-engine item to `logging`, not `re`**: the engine is 77% of
  `logging`'s output, compiled in its most expensive mode.

## 2. What closes the remaining 1.5x

Pursue "emit smaller frames", which is none of the four candidates as worded. In order:

1. **Clear frames with one `memory.fill`** instead of a store per slot (`release`,
   `tir_wasm.py:1969-1979`); the emitter already uses bulk memory (`memory.copy`,
   `tir_wasm.py:2772`). By instruction encoding the clears are roughly 45% of spill bytes, so about
   0.5 MB of `logging`'s 1.72 MB (an estimate, not a measurement). Failure mode: small frames get
   slower at run time in engines that call out for `memory.fill`; use a slot threshold and
   benchmark programs, not only compiles.
2. **One frame per function, storing only references defined since the previous site.**
   Removes the repeated stores. Failure modes: a stale slot in a live frame retains an object, so
   weak-reference and finalizer timing can change (`weakrefprobe`, GC stress); handlers that
   restore the stack pointer; generators.
3. **Fewer kept companions in dynamic programs.** Do not narrow identity scope by module: that
   was shipped and withdrawn twice (v0.8.0 recompiles, v0.9.0 by-value crossing, `identity-inert`
   retired; `docs/dynamic-any.md:1969-1986`). A per-function proof extending `gen_numeric_flags`
   (`functions.py:227-258`) fails silently on `is`/`id()`; defer until 1 and 2 are measured.

The four listed candidates:

- **Emit less by pruning**: static reachability gives 0. Dispatch is closed-world over declared
  subclasses with `tag > 0` (`calls.py:1501-1560`), with no record of which classes are
  constructed. Pruning by instantiation changes the joined result type of calls already compiled,
  so it needs a fixpoint or restart, and must see every creation path (class values, dynamic
  constructors). I did not count dispatch arms; M0 should, but the per-file table above bounds the
  gain: `logging`'s own hierarchy is 8% of the code.
- **Load less**: `loader.py:2851` protects a fixed load set. Imports in a library function are
  deferred (`loader.py:5396-5444`); after module-level loading they become a lazy `init` if the
  module is loaded anyway, else a `badimport` that errors only if that function compiles
  (`loader.py:2841-2862`). The loader cannot know which functions will compile, and every loaded
  module's init is compiled unconditionally (`program.py:3239-3244`). Moving imports into
  functions therefore either loads the module anyway or adds a rejection. Real deferral needs
  loader and discovery changes and alters import-time behaviour (init order, attributes such as
  `logging.re`, class attributes holding compiled patterns). In `logging` only `traceback`,
  `posixpath` (+`genericpath`, `stat`) and `collections.abc` are function-only: about 1,200 of
  17,477 lines. Load is 131 of about 890 ms. Not worth it.
- **Cheaper root analysis by proving calls non-collecting**: the list is nearly tight. Running the
  runtime's own analysis (`wasm/spill_roots.py:893`) on `runtime.wasm`: 303 of 711 named entries
  never collect and return, against 87 listed (`tir_wasm.py:67-80`). Weighted by `logging`'s 8,037
  runtime call sites: 926 listed; 4,797 really collect; 1,904 never return (`pys_raise`,
  `pys_throw`, recursion errors) and keep nothing outside a `try`; 410 are provable but unlisted
  (`pys_dyn_unbox` 228, `pys_bytes_get` 60). Listing them removes about 6% of frame sites (4% in
  `re`). Cheap, checked by `wasm/check_no_collect.py`, but small.
- **Allocate less**: mostly follows from smaller frames. Collection with guest roots is 19
  collections / 316 ms, without 13 / 163 ms.

Deciding M0 measurements: spill bytes per program (the env var exists); guest-root time split into
`spill_sets` and `spill`/`release` emission; frame sites and mean kept references per function;
and whether the tool call's time includes the host compiling the emitted 2 MB module.

Upper bound for `logging`, native: guest roots cost about 225 ms of backend and 150 ms of
collection, about 40% of the compile.

## 3. Is byte identity a sufficient oracle for M1?

Sufficient for output correctness only if the corpus exercises the changed paths. Add:

- Proof of coverage, by count: dynamic-`Any` programs (companion and `HI` locals), a function
  that triggers the `late` re-emission, `try`/invoke sites, `gen.resume`, `vtuple.make`.
- Identity under `WASM_GUEST_ROOTS=0`, `WASM_LINES=0` and `WASM_EH=standard`: liveness will be
  shared by spill sets and colouring, and a variant can hide a bug the default masks.
- Identical refusals: same `Refused` reason, stderr and exit status, not only identical modules.
- The hosted emitter (CPython running `wasm/tir_wasm.py`) as a third implementation.
- Resource gates under a fixed `PYSTACHY_GC_MIN`: peak memory and collection count, since Wasm
  memory never shrinks.

## 4. What is missing

Emitted size as a tracked quantity, and a milestone that is allowed to change output. The design
treats backend cost as analysis cost, but two thirds of `logging`'s module is spill code that a
byte-identical M1 must still write. Add "M1b: smaller frames" with its own oracle: the Wasm
execution corpus, GC stress, `weakrefprobe`, and program benchmarks, because the IR does not change
and `irsame` cannot see it.
