# Code mode compiles after M1: where the time goes

Local, Node 22.23 on Linux x86-64, the compiler built as Wasm at 7090a58a9 (M1, draft PR #2062) unless stated. Run-to-run spread on this VM was about ±10% with the machine otherwise idle; compare alternating runs only.

## Latency (`bench/startup/codemode_compile.mjs`, medians)

| Build | `json` | `re` | `logging` |
|---|---|---|---|
| #2055 (a7e092ca2), 3 × 10 rounds | 49.6–50.4 ms | 431–444 ms | 1431–1500 ms |
| M1, 3 × 10 rounds, alternating with #2055 | 45.2–48.9 ms | 334–383 ms | 964–1119 ms |
| M1, 2 × 20 rounds, a later session | 47.2–50.9 ms | 367–379 ms | 1131–1273 ms |
| M1 + #2047 (32 MiB window), 2 × 20 rounds, alternating with the row above | 49.2–50.4 ms | 401–405 ms | 1126–1238 ms |

Collector statistics (`PYSTACHY_GC=stats`, median of 5):

| Build | `re` collections, ms, peak | `logging` collections, ms, peak |
|---|---|---|
| #2055 | 15, 148 ms, 53.5 MiB | 22, 413 ms, 153.9 MiB |
| M1 | 8, 73–76 ms, 49.7 MiB | 14, 256–343 ms, 122.9 MiB |
| M1 + #2047 | 4, 46 ms, 67.7 MiB | 10, 287 ms, 131.0 MiB |

On top of M1, the 32 MiB window halves `re`'s collections but not its latency, and raises its peak by 18 MiB.

## Allocation (uncommitted counter, `alloc_proto_v3.diff`; median of 5)

`logging`: 736 MiB before, 422 MiB after. The Wasm backend's phases went from about 490 MiB to 182 MiB (convert 28.4, prepare 8.0, code 50.3, liveness 37.9, structure 7.5, colors 32.5, encode 17.1). The rest, about 240 MiB, is the frontend.

## CPU profile (`node --cpu-prof`, one compile after `warm()`, inclusive share of `compile_program`)

| | `json` | `re` | `logging` |
|---|---|---|---|
| Lexing and parsing (`Loader.parse_source`) | 10.8% | 10.7% | 10.9% |
| Loading in all (`Loader.program`) | 25.1% | 20.6% | 22.3% |
| Type discovery (`gen_discover_code`) | 30.4% | 26.8% | 25.9% |
| Wasm backend (`Emitter.module`) | 18.6% | 29.0% | 31.1% |
| Collection at safe points (`pys_gc_safepoint`) | 1.5% | 14.3% | 23.2% |

The collector's mark (`scan`) is the largest single function: 316 ms of a `logging` compile, half at the frontend's statement safe points and half at the backend's. Allocation slow paths outside collection total 73 ms, spread over many callers (the largest, `bytearray._reserve`, 8 ms). `Loader.init_fails` parses modules only to learn whether their import fails: 76 ms of `logging`. Zeroing new regions (`memset` under `pages_take`; WASI's `map_pages` clears what `aligned_alloc` returns) costs about 34 ms of `logging`; not checked: how much of that memory is fresh from `memory.grow`, and so zero already.

Lexing and parsing stay under the 15% of `json` that design v1 set for M4 (pre-parsed library artifacts).

Probes: `probes/m1/stagecount.mjs` (stage counts and times for one compile), `probes/m1/peak.mjs` (collector statistics for a given compiler).
