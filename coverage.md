## Hosted compiler coverage

Commit `14d5413bbe96e0c993f7c6a1e4c77c6916a048e5`: statements **95.6%** (71797 of 75103) and branches **91.9%** (37183 of 40470); 94.3% together, coverage.py's total. 5 suites, 11817 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (16 shards) | 11437 passed, 0 failed | 11453 | 8255 s | 93.3% | 89.1% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 198 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 179 | 235 s | 44.2% | 36.9% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 536 s | 30.4% | 21.3% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 758 tests, OK | 9 | 104 s | 49.2% | 42.6% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 123 programs | 123 | 269 s | 57.0% | 51.0% |
| **all** | | | **11817** | | **95.6%** | **91.9%** |

The other suites run 1729 statements and 1114 branches that the corpus does not.

### Changed since d3f771c4597f1f2a0f2a7b958d4745827b3cd71d (merge base `d3f771c4597f`)

Changed statements: 1075 of 1137 run (94.5%); their branches: 648 of 710 taken (91.3%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/analysis.py` | 254, 256, 265, 295, 297-302, 334, 375-376 | 253->254, 255->256, 264->265, 294->295, 296->297, 298->299, 298->300, 300->301, 300->302, 333->334, 374->375, 375->374, 375->376 |
| `src/pystachy_compiler/bigints.py` | 574 | 573->574 |
| `src/pystachy_compiler/builtins.py` | 2964-2966, 2971-2972, 2988, 3001, 3006, 3027-3028, 3031, 3088 | 2962->2964, 2964->2965, 2964->2966, 2969->2971, 2987->2988, 3000->3001, 3005->3006, 3022->3027, 3023->3022, 3025->3023, 3030->3031, 3076->3078, 3087->3088 |
| `src/pystachy_compiler/conversions.py` | - | 377->379 |
| `src/pystachy_compiler/declarations.py` | 2938-2939, 2972, 3006, 3017, 3157, 3177, 3183-3186, 3226, 3231, 3233 | 2928->2930, 2936->2938, 2971->2972, 2994->2986, 3005->3006, 3016->3017, 3029->exit, 3156->3157, 3175->3174, 3176->3177, 3184->3185, 3184->3188, 3185->3184, 3185->3186, 3225->3226, 3230->3231, 3232->3233 |
| `src/pystachy_compiler/driver.py` | 411-417, 424 | 423->424 |
| `src/pystachy_compiler/dynamic.py` | 8595 | 8594->8595 |
| `src/pystachy_compiler/emission.py` | 153 | 152->153 |
| `src/pystachy_compiler/expressions.py` | 297 | 296->297 |
| `src/pystachy_compiler/interfaces.py` | 197, 234, 253 | 196->197, 233->234, 252->253 |
| `src/pystachy_compiler/reflection.py` | - | 3558->3559 |
| `src/pystachy_compiler/templates.py` | 408, 413, 416, 518, 559-560, 601, 1244 | 407->408, 412->413, 415->416, 517->518, 558->559, 600->601, 1243->1244 |
| `src/pystachy_compiler/unions.py` | - | 664->669 |
| `src/pystachy_compiler/utils.py` | - | 926->918 |

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 2213 | 91 | 95.9% | 1792 | 107 | 94.0% | 95.1% | 95.0% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1067 | 37 | 96.5% | 434 | 41 | 90.6% | 94.8% | 94.8% |
| `src/pystachy_compiler/builtin_bases.py` | 470 | 33 | 93.0% | 250 | 31 | 87.6% | 91.1% | 91.1% |
| `src/pystachy_compiler/builtins.py` | 3699 | 176 | 95.2% | 2214 | 176 | 92.1% | 94.0% | 93.3% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 235 | 59 | 74.9% | 116 | 35 | 69.8% | 73.2% | 14.5% |
| `src/pystachy_compiler/callbacks.py` | 183 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 2016 | 84 | 95.8% | 1180 | 83 | 93.0% | 94.8% | 93.5% |
| `src/pystachy_compiler/class_proof.py` | 461 | 33 | 92.8% | 306 | 31 | 89.9% | 91.7% | 90.5% |
| `src/pystachy_compiler/class_values.py` | 683 | 24 | 96.5% | 336 | 27 | 92.0% | 95.0% | 95.0% |
| `src/pystachy_compiler/containers.py` | 1353 | 47 | 96.5% | 724 | 49 | 93.2% | 95.4% | 95.4% |
| `src/pystachy_compiler/conversions.py` | 432 | 14 | 96.8% | 274 | 13 | 95.3% | 96.2% | 96.2% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 203 | 0 | 100.0% | 142 | 6 | 95.8% | 98.3% | 66.7% |
| `src/pystachy_compiler/declarations.py` | 3856 | 212 | 94.5% | 2584 | 222 | 91.4% | 93.3% | 92.6% |
| `src/pystachy_compiler/diagnostics.py` | 192 | 35 | 81.8% | 62 | 19 | 69.4% | 78.7% | 78.7% |
| `src/pystachy_compiler/driver.py` | 1407 | 304 | 78.4% | 598 | 211 | 64.7% | 74.3% | 61.7% |
| `src/pystachy_compiler/dynamic.py` | 6498 | 308 | 95.3% | 3040 | 329 | 89.2% | 93.3% | 93.3% |
| `src/pystachy_compiler/dynamic_proof.py` | 337 | 5 | 98.5% | 188 | 4 | 97.9% | 98.3% | 92.0% |
| `src/pystachy_compiler/emission.py` | 1333 | 43 | 96.8% | 726 | 58 | 92.0% | 95.1% | 93.9% |
| `src/pystachy_compiler/exceptions.py` | 1526 | 50 | 96.7% | 742 | 45 | 93.9% | 95.8% | 95.8% |
| `src/pystachy_compiler/expressions.py` | 6240 | 172 | 97.2% | 3576 | 180 | 95.0% | 96.4% | 96.4% |
| `src/pystachy_compiler/flow.py` | 861 | 4 | 99.5% | 606 | 8 | 98.7% | 99.2% | 98.6% |
| `src/pystachy_compiler/frames.py` | 162 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 515 | 8 | 98.4% | 254 | 10 | 96.1% | 97.7% | 85.8% |
| `src/pystachy_compiler/gen.py` | 3674 | 2 | 99.9% | 6 | 0 | 100.0% | 99.9% | 99.8% |
| `src/pystachy_compiler/generators.py` | 1137 | 36 | 96.8% | 458 | 39 | 91.5% | 95.3% | 95.3% |
| `src/pystachy_compiler/interfaces.py` | 928 | 53 | 94.3% | 490 | 57 | 88.4% | 92.2% | 92.2% |
| `src/pystachy_compiler/ir.py` | 371 | 6 | 98.4% | 160 | 6 | 96.2% | 97.7% | 95.1% |
| `src/pystachy_compiler/ir_module.py` | 127 | 1 | 99.2% | 2 | 1 | 50.0% | 98.4% | 96.9% |
| `src/pystachy_compiler/ircheck.py` | 1083 | 32 | 97.0% | 814 | 33 | 95.9% | 96.6% | 86.2% |
| `src/pystachy_compiler/lexer.py` | 681 | 31 | 95.4% | 374 | 30 | 92.0% | 94.2% | 94.2% |
| `src/pystachy_compiler/llvm_abi.py` | 12 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/llvm_state.py` | 25 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/loader.py` | 5179 | 261 | 95.0% | 3262 | 286 | 91.2% | 93.5% | 93.3% |
| `src/pystachy_compiler/local_versions.py` | 60 | 0 | 100.0% | 40 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/lower_module.py` | 539 | 17 | 96.8% | 292 | 11 | 96.2% | 96.6% | 58.1% |
| `src/pystachy_compiler/lowering.py` | 616 | 2 | 99.7% | 350 | 4 | 98.9% | 99.4% | 98.9% |
| `src/pystachy_compiler/machine_ir.py` | 133 | 1 | 99.2% | 78 | 1 | 98.7% | 99.1% | 93.4% |
| `src/pystachy_compiler/memory_ir.py` | 47 | 5 | 89.4% | 24 | 5 | 79.2% | 85.9% | 69.0% |
| `src/pystachy_compiler/module.py` | 41 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/names.py` | 37 | 0 | 100.0% | 12 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/optimizations.py` | 1899 | 41 | 97.8% | 1110 | 51 | 95.4% | 96.9% | 96.5% |
| `src/pystachy_compiler/parser.py` | 2100 | 104 | 95.0% | 1172 | 102 | 91.3% | 93.7% | 93.7% |
| `src/pystachy_compiler/patterns.py` | 467 | 22 | 95.3% | 254 | 21 | 91.7% | 94.0% | 94.0% |
| `src/pystachy_compiler/pipeline.py` | 185 | 9 | 95.1% | 54 | 10 | 81.5% | 92.1% | 87.4% |
| `src/pystachy_compiler/program.py` | 2569 | 107 | 95.8% | 1768 | 126 | 92.9% | 94.6% | 94.5% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 3077 | 180 | 94.2% | 1580 | 172 | 89.1% | 92.4% | 92.4% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 424 | 3 | 99.3% | 140 | 3 | 97.9% | 98.9% | 98.9% |
| `src/pystachy_compiler/statements.py` | 2268 | 81 | 96.4% | 1246 | 89 | 92.9% | 95.2% | 95.1% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 130 | 0 | 100.0% | 78 | 2 | 97.4% | 99.0% | 95.7% |
| `src/pystachy_compiler/symbols.py` | 243 | 3 | 98.8% | 36 | 3 | 91.7% | 97.8% | 97.8% |
| `src/pystachy_compiler/syntax.py` | 239 | 6 | 97.5% | 138 | 7 | 94.9% | 96.6% | 95.0% |
| `src/pystachy_compiler/templates.py` | 1467 | 66 | 95.5% | 890 | 81 | 90.9% | 93.8% | 93.8% |
| `src/pystachy_compiler/union_arithmetic.py` | 413 | 19 | 95.4% | 224 | 17 | 92.4% | 94.3% | 94.3% |
| `src/pystachy_compiler/union_proof.py` | 1111 | 26 | 97.7% | 814 | 39 | 95.2% | 96.6% | 91.8% |
| `src/pystachy_compiler/union_state.py` | 699 | 6 | 99.1% | 416 | 11 | 97.4% | 98.5% | 98.1% |
| `src/pystachy_compiler/unions.py` | 1106 | 40 | 96.4% | 564 | 45 | 92.0% | 94.9% | 94.9% |
| `src/pystachy_compiler/utils.py` | 1047 | 67 | 93.6% | 574 | 50 | 91.3% | 92.8% | 89.2% |
| `src/pystachy_compiler/variables.py` | 2575 | 169 | 93.4% | 1538 | 172 | 88.8% | 91.7% | 91.6% |
