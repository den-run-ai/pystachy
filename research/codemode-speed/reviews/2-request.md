You reviewed an earlier request about making a Wasm-hosted compiler's per-snippet compiles faster. Three reviewers (including you) answered independently; below is the synthesized design v1 with new measurements. Please critique it briefly and concretely (at most ~800 words):

1. Is anything in M0–M4 wrongly ordered, unsafe for the byte-identical constraint, or likely to be a waste? Name it and say why.
2. The open problem: estimates leave roughly 1.5× between M1–M4 and the targets. Which of the four candidates (load less, emit less, allocate less, cheaper GC-root analysis), or what else, would you pursue, and what measurement in M0 should decide it? Be specific about failure modes, especially for "emit less" under whole-program dispatch tables and for trimming library import closures without changing program behavior.
3. Is "every corpus module byte-identical before and after, in both builds" a sufficient oracle for M1, or what else should gate it?
4. One thing the design is missing, if any.

---

# Faster code mode compiles: design v1 (after three independent reviews)

Context: the same system as in the earlier review request (self-hosted AOT compiler for a typed Python subset, whole-program inference, direct Wasm emitter; code mode runs the compiler built as Wasm, one fresh instance per snippet). Targets (warm, Node): `import json` ≤ 20 ms, `import re` ≤ 150 ms, `import logging` ≤ 500 ms. Hard constraints unchanged: Wasm-built output byte-identical to native and deterministic; never change what a compiled program does or start rejecting one; per-compile isolation and memory cap; no LLVM in the browser.

## New measurements (current main)

| | tool call | `import json` | `import re` | `import logging` |
|---|---|---|---|---|
| Wasm build, warm, 16 MiB GC window | 4.5 ms | 50 ms | 506 ms | 1.53 s |
| Wasm build, warm, 32 MiB window (proposed change) | 4 ms | 50 ms | 426 ms | 1.47 s |
| Collection in Wasm build (16 → 32 MiB) | 0 | 11 ms → 0 | 171 → 116 ms (14 → 7 GCs) | 592 → 458 ms (22 → 17) |
| Linear memory at end (16 → 32 MiB) | 16 → 16 MiB | 32 → 40 | 64 → 82 | 164 → 164 |
| Native, whole attempt | 0.6 ms | 18 ms | 245 ms | 890 ms |
| Native: load / typing / backend share | | 44 / 15 / 23 % | 22 / 18 / 48 % | 15 / 20 / 55 % |
| Library files / lines loaded | | 2 / 868 | 8 / 5,233 | 28 / 17,477 |
| Allocation without collecting (Wasm build) | 18 MiB | 70 MiB | 534 MiB | 2,126 MiB |

- Cost is roughly linear in library lines loaded: 21, 47, 50 µs/line native.
- The backend's GC-root analysis (guest roots: which values must be spilled to a shadow stack around calls that can collect) and its frames cost about 19% of `re` and 25% of `logging` natively (bound measured by disabling it, which changes output).
- Code findings: parse results are position-dependent (file index in every node, a global lambda counter, names/tables keyed by absolute line); syntax trees are mutated by the loader, by each typing attempt (logged/undone), and destroyed by the backend; speculative "dry" typing keeps its side effects (specializations, refinements), so it is not memoizable beyond the existing per-statement memo; a persistent compiler instance would leak process-level state between compiles. Only two programs are compared byte-for-byte between the Wasm-built and native compilers in CI.
- In a hosted (CPython) profile of the `re` compile, the emitter's time spreads over spill-set computation, two liveness fixpoints, interference-graph colouring, LEB encoding and string-keyed operand handling; no single hotspot.

## Plan

**M0 — Instrument (no behavior change).** Stage timings in the Wasm build with backend sub-phases (IR conversion, spill sets, structuring, emission, colouring, second emissions); bytes allocated per phase; lex+parse timer; outermost dry-typing timer; host split (instantiate, static init, compile, output `WebAssembly.compile`, host file I/O). Count emitted functions and how many are reachable from module init through calls and dispatch tables. Add a corpus-wide byte comparison of Wasm-built versus native compiler output (a tool, run nightly).

**M1 — Backend and allocation, byte-identical.** Oracle: every module of the Wasm corpus and the four snippets identical byte-for-byte before and after, in both builds. Work: bitset liveness shared by spill sets and colouring with a worklist; keep-lists computed per block at emission instead of stored per call; avoid the second emission (pre-pass); interference without quadratic set building; no per-instruction string splitting or int↔str round trips in the IR conversion. Exit: backend time halved, `logging` allocation < 1 GiB, no rise in peak memory.

**M2 — Build level.** `-O3`, `wasm-opt -O3`, LLVM PGO trained on a broad snippet set. Keep if ≥ 7% for ≤ 10% more download.

**M3 — Host and start-up.** Remove per-compile temp-dir/file round trips in the Node host; snapshot after static initialization only (≈ 3.5 MiB image) if static init costs ≥ 2 ms in the Wasm build; an output cache keyed by source, resolved import contents, compiler build and settings, scoped to the caller's isolation boundary.

**M4 — Conditional: position-independent parse results, then per-library pre-parsed artifacts.** First, as its own refactor checked by IR identity across the corpus: per-file lambda numbering, and a single relocation routine for file-index and line-keyed state. Then lexer/parser output for trusted `lib/` modules precomputed at build time in an inert, offset-based format, loaded on import and materialized per load (trees are mutated, so per-load copies). Only if M0 shows lex+parse ≥ 15% of `json` and ≥ 8% of `re` in the Wasm build.

**Deferred or rejected:** cross-compile typing memos; a persistent compiler instance; a full-heap snapshot of parsed libraries; separately compiled library modules in general. A restricted form (a regex engine moved behind the runtime's fixed ABI, as CPython does with `_sre`) only if M1–M3 leave `re` more than 2× from its target.

## Open problem: the remaining ~1.5×

Estimates (not measurements) after M1–M4: about 30 ms, 240 ms and 750 ms. Candidates for the rest:
1. Load less: the library modules are this project's own copies, so their import closures can be trimmed (e.g. `logging` pulls 28 files at module level; imports inside functions of modules not imported at module level are currently rejected, so they cannot be deferred today).
2. Emit less: if M0 shows many emitted functions unreachable (methods kept for dispatch tables of classes never instantiated, or never called), prune them — this changes output in both builds, so it needs the IR-identity tooling and program-behavior tests rather than byte identity.
3. Allocate less across the whole frontend (2.1 GiB for `logging`): a throughput programme on hot data structures.
4. Cheaper GC-root analysis: compute spill sets once per function from a dominator-based or SSA-based liveness, or only around calls that can actually collect (fewer collecting calls ⇒ fewer roots).
