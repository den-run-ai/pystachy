# Design review request: making a Wasm-hosted compiler's per-snippet compiles faster

You are reviewing a performance design for an ahead-of-time compiler for a statically typed subset of Python. Please be concrete and critical: rank options, name failure modes, and say what you would measure first. Assume an expert audience; skip generic advice.

## System

- The compiler is written in the Python subset it compiles and is self-hosting. It does **whole-program type inference**: a function's typed IR depends on its callers' argument types (functions are specialized per call-site type signature), class layouts and type tags are assigned per program, and dispatch tables are built from the whole program. Library modules (`json`, `re`, `logging`, ...) are compiled from Python source in a `lib/` directory together with the user's program, every time.
- Pipeline per compile: load (lex + parse every imported module, declarations), typing/inference (including speculative "dry" typing passes that are discarded and redone), optimization, finalization into a typed IR, then a backend. Natively the backend is LLVM. In "code mode" there is no LLVM: a **direct Wasm emitter** (also written in the subset) turns typed IR into a Wasm module that imports a separately shipped runtime module (shared linear memory, a precise mark-sweep GC with conservative stack scanning written in C).
- "Code mode" runs the **compiler itself built as a Wasm module** (built through LLVM at -O2 as a WASI command, ~8.8 MB) inside Node or a browser. An AI agent sends short Python snippets; each snippet is compiled in a **fresh compiler instance** (fresh linear memory, capped at 256 MiB), then run in a fresh sandboxed instance. The compiler's GC collects only at safe points; its heap is linear memory, which never shrinks, so peak heap is the compile's memory cost. The minimum allocation between collections is 16 MiB (raising it to 32 MiB makes warm compiles ~8–9% faster but raises the `re` compile's peak from 64 to 84 MiB).
- The package is 12.7 MB (2.1 MB brotli over HTTP). V8 compiles the compiler's Wasm lazily; a `warm()` call pre-runs a compile on worker threads to get TurboFan code.

## Measurements (Node 22, Linux x86-64, median of warm compiles in one host)

| Snippet | Wasm-built compiler, warm | Same compiler built natively |
|---|---|---|
| a tool call (no imports) | 6–7.5 ms | — |
| `import json` | 51–56 ms | 38.5 ms |
| `import re` | 424–467 ms | 266 ms |
| `import logging` | about 1.5 s | 1.08 s |

CPU profile of 30 warm `import json` compiles: loading 24% (lexer + parser 13%), the Wasm backend 35%, GC 5%, typing most of the rest. Zeroing new heap regions showed as 11% of the profile, but skipping it for memory that `memory.grow` just added left the medians unchanged (cost moved to first-touch page faults). Previous analysis concluded that reusing parsed modules alone saves at most ~a quarter, because typed IR depends on callers.

## Hard constraints

1. The Wasm-built compiler must write **byte-identical modules** to the native compiler (a corpus-wide check enforces this), and output must be deterministic.
2. Never change what a correctly compiled program does; no new rejections of programs that compile today.
3. Each compile must remain isolated (no state leaking between snippets from different callers), memory-capped, and work in browsers without LLVM, without threads if cross-origin isolation is unavailable.
4. Download size matters (agents and pages load the package cold), but a few MB more is negotiable for a large speedup.

## Goal

Roughly: `import json` ≤ 20 ms, `import re` ≤ 150 ms, `import logging` ≤ 500 ms warm, without hurting the no-import case or cold start much.

## Candidate directions (please rank, critique and add)

A. **Snapshot pre-initialization** (Wizer-style): run the compiler to a quiescent point after lexing/parsing (and maybe declaring) the common `lib/` modules, then snapshot linear memory and globals into a new compiler module whose data segments hold that state; each compile instantiates from the snapshot. Questions: how to keep output byte-identical when the normal path would have loaded modules in program order (counters, interning order, dict iteration order, symbol numbering)? Cache only immutable parse results keyed by path+hash vs. snapshotting registered modules? GC heap state, mutable globals, function-table contents, stack pointer — pitfalls? Instantiation cost of a 30–60 MB data image per compile in V8 (memcpy vs copy-on-write), and download size.

B. **Lazy parsing of trusted `lib/` function bodies** (record token ranges, parse on first use); user code still parsed eagerly so syntax errors keep being reported.

C. **Backend (35%) work reduction**: profile-guided fixes in the emitter (encoding, liveness, register/local allocation), emitting fewer functions, or memoizing emitted function bodies across compiles (needs relocation of function/data/type indices).

D. **Typing work reduction**: the speculative dry typing passes may double work; memoize per-(function, argument types) results within a compile; or across compiles in a persistent "reactor" compiler instance — but whole-program facts (overrides, class layouts) can invalidate them.

E. **Separately compiled library modules** linked at instantiation (they would share the runtime's memory and table), with a stable interface for e.g. `re` and `json`. Conflicts with whole-program inference, per-program class IDs/layouts and specialization; is there a sound restricted version (e.g. modules whose interface is fixed to concrete types like `str`, `list[str]`, opaque `Match` objects, plus dynamic `Any` for `json`)?

F. **Host/build-level**: build the compiler module at -O3, wasm-opt -O3, LLVM PGO from a representative compile set, tuning V8 tiering; a persistent compiler instance across compiles (with a heap reset by snapshot restore rather than re-instantiation).

G. **Output caching** of compiled snippet modules keyed by (source, compiler version, settings) — helps only repeated snippets.

## What I want from you

1. Your ranking of A–G (and anything missing) by expected speedup per unit of engineering risk, for the stated goals and constraints. Quantify where you can from the profile above.
2. The single biggest risk to byte-identical output in A and D, and how you would design around it.
3. For A: concrete mechanism for snapshotting a C-runtime/LLVM-built WASI module (which globals, `__stack_pointer`, `__heap_base`, table, `memory.grow` state), and whether snapshot restore per compile can beat re-instantiation + re-parsing in V8 and in browsers.
4. For E: is there a sound restricted form worth doing, or should it be rejected outright? Why?
5. A recommended first milestone with its measurement plan (what numbers would prove or kill each direction quickly).
