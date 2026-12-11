# Code-mode frontend: where time and allocation go, and what to cut

Claude Fable 5.2 (high), base 7090a58a9 (#2062). Saved from the agent's hand-back; evidence files
are beside this one.

## Where it goes

Time, `logging` (CPU profile, 1,272 ms; `re` in brackets): backend 454 (196) of which collector
132 (54); discover 330 (157), collector 102 (30); load 284 (121), collector 19; declare / normalize /
optimize / finalize 61 / 38 / 34 / 17.

- Load, outside the collector (265 ms): lexer 80 (`word` 27, `run` 21, `op` 18), parser 58
  (`peek` 10.5), `Loader.parse` rewrites 17, about 110 spread over whole-tree walkers (none above 25).
- Discover, outside the collector (227 ms): flat (`Gen.add` 14, `numeric_proof` 12).
- Across stages: `pys_eq` 110 ms (66 frontend), `dict_find_str` 84, `memset` 59 (35 zeroing pages).
- `Loader.init_fails` (76 ms in the post-M1 profile) is the module's only parse, reused by `load()`;
  its own cost is 2.8 ms. Function-body retries and `dry()` typing are negligible.

Allocation (sampling, one sample per 16 KiB): `logging` 414.2 MiB (backend 176.8, discover 120.0,
load 64.4, declare..finalize 43.1); `re` 153.9 (backend 75.0, discover 37.8, load 18.8).

- Discover: `Gen.numeric_proof` 26.0 MiB (`logging` only), `ir.value_definitions` 12.4 (`re` 5.6).
- Load: `parse_source` 27.8 (parser 19.6, lexer 8.2), `simplify` 11.2, `deftime` 5.3,
  `surely_binds` 5.0, `target_names` 4.1.

Collector (`logging`: 14 collections, about 300 ms, peak 124 MiB): marking is about 80% of
collection time, about 0.65 ms per MiB scanned. About 80% of all marking is frontend-created data
(IR built so far 49% of discover's marking, the loader's AST 35%, declarations 13%).

## Ranked changes

1. Lexer fast paths (`proto1_lexer.diff`): operators by first character, `ord()` tests in `word`
   and the main loop, identifier validation only for words with non-ASCII bytes, comments skipped
   with `find`. 17-23% of load for every snippet.
2. Numeric proof names only the globals the body spells (`proto2_numeric_proof.diff`): 23.4 MiB and
   one collection in `logging`.
3. Do not zero fresh WASI linear memory (`proto3_map_pages.diff`, runtime.c): measurable only for
   `json`; changes programs' runtime too, so needs its own gates.
4. `value_definitions` in `gen_instantiate` builds an unread `makers` dict: 12.4 MiB (`logging`),
   5.6 (`re`). Not prototyped.
5. More lexer/parser (`literal()`, `Parser.peek`); 6. string-kind comparisons (`pys_eq`, outside
   the byte-identical lane); 7. whole-tree walker merging (poor return); 8. generational collection.

## Prototypes 1+2 measured (`proto12.diff`)

- Allocation: `logging` 414.2 -> 390.8 MiB; discover 120.0 -> 96.6; collections 14 -> 13; peak
  124.0 -> 120.6 MiB. `re`, `json` unchanged.
- Time, 31 interleaved rounds on a loaded machine, median (min) ms: `logging` attempt 1192 (1014)
  -> 1103 (963); load 233 -> 193; discover 357 -> 314. `re` attempt 394 (347) -> 376 (335). `json`
  within noise. See `bench_final.txt`.
- Byte identity (native emitters): 6,307 of 6,307 programs (programs, errors, deviations) identical
  in module bytes, exit status and stderr (`compare_proto12.txt`).
- Lexer token differential: 8,254 files in both modes, 10.5M tokens, 0 differences; 200,000 random
  sources, 0 differences. Numeric proof differential: 40,901 proofs over 307 programs, 0 differ.

Not run: `make` and fixed points, `make irsame`, `make verify`, lint, GC stress.
