## Hosted compiler coverage

Commit `3b26099d8fd9f11579e69e3aa97de6f6817beb9f`: statements **94.1%** (78549 of 83435) and branches **89.9%** (41036 of 45624); 92.7% together, coverage.py's total. 5 suites, 13031 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (24 shards) | 12638 passed, 0 failed | 12662 | 8411 s | 92.0% | 87.4% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 200 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 180 | 191 s | 42.2% | 34.6% |
| cache | `tests/cache.sh` | 104 passed, 0 failed | 56 | 559 s | 31.8% | 23.2% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 809 tests, OK | 9 | 159 s | 47.1% | 40.3% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 124 programs | 124 | 411 s | 54.1% | 47.5% |
| **all** | | | **13031** | | **94.1%** | **89.9%** |

The other suites run 1792 statements and 1169 branches that the corpus does not.

### Changed since 639695b7bc1eef875af4316cbc3f8b1f533ef1e0 (merge base `639695b7bc1e`)

Changed statements: 286 of 304 run (94.1%); their branches: 144 of 160 taken (90.0%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/calls.py` | 765, 1377, 1380, 1394 | 764->765, 1376->1377, 1378->1380, 1393->1394 |
| `src/pystachy_compiler/driver.py` | 2150-2151, 2440-2441, 3262, 3544 | 2148->2150, 3261->3262, 3409->3422 |
| `src/pystachy_compiler/generators.py` | - | 562->exit, 591->593 |
| `src/pystachy_compiler/loader.py` | 4364, 4366, 4370 | 4363->4364, 4365->4366, 4369->4370 |
| `src/pystachy_compiler/runtime_parts.py` | 21, 32, 35, 47-48 | 20->21, 24->19, 31->32, 34->35 |

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 2663 | 137 | 94.9% | 2156 | 161 | 92.5% | 93.8% | 93.8% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1085 | 37 | 96.6% | 446 | 42 | 90.6% | 94.8% | 94.8% |
| `src/pystachy_compiler/builtin_bases.py` | 569 | 35 | 93.8% | 292 | 35 | 88.0% | 91.9% | 91.9% |
| `src/pystachy_compiler/builtins.py` | 4123 | 207 | 95.0% | 2468 | 212 | 91.4% | 93.6% | 93.0% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 235 | 59 | 74.9% | 116 | 35 | 69.8% | 73.2% | 14.5% |
| `src/pystachy_compiler/callbacks.py` | 184 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 2682 | 125 | 95.3% | 1554 | 129 | 91.7% | 94.0% | 93.0% |
| `src/pystachy_compiler/class_proof.py` | 515 | 34 | 93.4% | 354 | 33 | 90.7% | 92.3% | 91.6% |
| `src/pystachy_compiler/class_values.py` | 693 | 25 | 96.4% | 344 | 29 | 91.6% | 94.8% | 94.8% |
| `src/pystachy_compiler/containers.py` | 1372 | 44 | 96.8% | 738 | 45 | 93.9% | 95.8% | 95.8% |
| `src/pystachy_compiler/conversions.py` | 434 | 14 | 96.8% | 276 | 13 | 95.3% | 96.2% | 96.2% |
| `src/pystachy_compiler/coroutines.py` | 668 | 41 | 93.9% | 282 | 41 | 85.5% | 91.4% | 91.4% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 289 | 0 | 100.0% | 196 | 3 | 98.5% | 99.4% | 70.5% |
| `src/pystachy_compiler/declarations.py` | 4106 | 216 | 94.7% | 2752 | 228 | 91.7% | 93.5% | 92.9% |
| `src/pystachy_compiler/diagnostics.py` | 349 | 113 | 67.6% | 132 | 73 | 44.7% | 61.3% | 59.9% |
| `src/pystachy_compiler/driver.py` | 2739 | 1430 | 47.8% | 1468 | 1050 | 28.5% | 41.1% | 35.0% |
| `src/pystachy_compiler/dynamic.py` | 6598 | 303 | 95.4% | 3088 | 327 | 89.4% | 93.5% | 93.5% |
| `src/pystachy_compiler/dynamic_proof.py` | 416 | 7 | 98.3% | 260 | 8 | 96.9% | 97.8% | 91.0% |
| `src/pystachy_compiler/emission.py` | 1358 | 42 | 96.9% | 746 | 59 | 92.1% | 95.2% | 94.1% |
| `src/pystachy_compiler/exceptions.py` | 1840 | 71 | 96.1% | 922 | 66 | 92.8% | 95.0% | 95.0% |
| `src/pystachy_compiler/expressions.py` | 6326 | 175 | 97.2% | 3642 | 180 | 95.1% | 96.4% | 96.4% |
| `src/pystachy_compiler/flow.py` | 867 | 4 | 99.5% | 612 | 8 | 98.7% | 99.2% | 98.6% |
| `src/pystachy_compiler/frames.py` | 162 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 562 | 9 | 98.4% | 290 | 13 | 95.5% | 97.4% | 86.7% |
| `src/pystachy_compiler/gen.py` | 3831 | 2 | 99.9% | 6 | 0 | 100.0% | 99.9% | 99.8% |
| `src/pystachy_compiler/generators.py` | 1503 | 59 | 96.1% | 702 | 66 | 90.6% | 94.3% | 94.3% |
| `src/pystachy_compiler/interfaces.py` | 1090 | 58 | 94.7% | 564 | 66 | 88.3% | 92.5% | 92.5% |
| `src/pystachy_compiler/ir.py` | 414 | 7 | 98.3% | 196 | 7 | 96.4% | 97.7% | 95.4% |
| `src/pystachy_compiler/ir_module.py` | 129 | 1 | 99.2% | 2 | 1 | 50.0% | 98.5% | 96.9% |
| `src/pystachy_compiler/ircheck.py` | 1217 | 45 | 96.3% | 904 | 42 | 95.4% | 95.9% | 85.0% |
| `src/pystachy_compiler/lexer.py` | 681 | 31 | 95.4% | 374 | 30 | 92.0% | 94.2% | 94.2% |
| `src/pystachy_compiler/llvm_abi.py` | 12 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/llvm_state.py` | 25 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/loader.py` | 6105 | 304 | 95.0% | 3924 | 337 | 91.4% | 93.6% | 93.4% |
| `src/pystachy_compiler/local_versions.py` | 60 | 0 | 100.0% | 40 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/lower_module.py` | 548 | 20 | 96.4% | 300 | 14 | 95.3% | 96.0% | 57.9% |
| `src/pystachy_compiler/lowering.py` | 762 | 5 | 99.3% | 454 | 9 | 98.0% | 98.8% | 98.4% |
| `src/pystachy_compiler/machine_ir.py` | 148 | 5 | 96.6% | 84 | 1 | 98.8% | 97.4% | 89.7% |
| `src/pystachy_compiler/memory_ir.py` | 47 | 5 | 89.4% | 24 | 5 | 79.2% | 85.9% | 69.0% |
| `src/pystachy_compiler/module.py` | 41 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/names.py` | 39 | 0 | 100.0% | 12 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/optimizations.py` | 1920 | 45 | 97.7% | 1122 | 52 | 95.4% | 96.8% | 96.2% |
| `src/pystachy_compiler/parser.py` | 2111 | 104 | 95.1% | 1178 | 102 | 91.3% | 93.7% | 93.7% |
| `src/pystachy_compiler/patterns.py` | 467 | 22 | 95.3% | 254 | 21 | 91.7% | 94.0% | 94.0% |
| `src/pystachy_compiler/pipeline.py` | 215 | 13 | 94.0% | 76 | 15 | 80.3% | 90.4% | 81.8% |
| `src/pystachy_compiler/program.py` | 2706 | 112 | 95.9% | 1862 | 131 | 93.0% | 94.7% | 94.6% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 3077 | 178 | 94.2% | 1580 | 170 | 89.2% | 92.5% | 92.4% |
| `src/pystachy_compiler/runtime_parts.py` | 25 | 5 | 80.0% | 14 | 4 | 71.4% | 76.9% | 76.9% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 438 | 3 | 99.3% | 140 | 3 | 97.9% | 99.0% | 99.0% |
| `src/pystachy_compiler/statements.py` | 2367 | 79 | 96.7% | 1320 | 90 | 93.2% | 95.4% | 95.3% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 142 | 0 | 100.0% | 82 | 2 | 97.6% | 99.1% | 98.2% |
| `src/pystachy_compiler/symbols.py` | 268 | 3 | 98.9% | 36 | 3 | 91.7% | 98.0% | 98.0% |
| `src/pystachy_compiler/syntax.py` | 250 | 6 | 97.6% | 146 | 7 | 95.2% | 96.7% | 95.2% |
| `src/pystachy_compiler/templates.py` | 1672 | 84 | 95.0% | 1022 | 100 | 90.2% | 93.2% | 93.2% |
| `src/pystachy_compiler/union_arithmetic.py` | 413 | 19 | 95.4% | 224 | 17 | 92.4% | 94.3% | 94.3% |
| `src/pystachy_compiler/union_proof.py` | 1301 | 26 | 98.0% | 974 | 39 | 96.0% | 97.1% | 93.1% |
| `src/pystachy_compiler/union_state.py` | 786 | 6 | 99.2% | 458 | 11 | 97.6% | 98.6% | 97.7% |
| `src/pystachy_compiler/unions.py` | 1123 | 38 | 96.6% | 578 | 43 | 92.6% | 95.2% | 95.2% |
| `src/pystachy_compiler/utils.py` | 1120 | 69 | 93.8% | 610 | 52 | 91.5% | 93.0% | 89.7% |
| `src/pystachy_compiler/variables.py` | 3095 | 233 | 92.5% | 1860 | 230 | 87.6% | 90.7% | 90.6% |
