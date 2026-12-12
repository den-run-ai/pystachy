## Hosted compiler coverage

Commit `f96efe15f6b92054e4b63cdacc8c44bcfc0a4335`: statements **95.6%** (68497 of 71628) and branches **91.9%** (35478 of 38602); 94.3% together, coverage.py's total. 5 suites, 10960 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (16 shards) | 10583 passed, 0 failed | 10599 | 8633 s | 93.2% | 89.0% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 196 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 177 | 334 s | 44.9% | 37.4% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 672 s | 30.9% | 21.7% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 747 tests, OK | 9 | 169 s | 49.9% | 43.3% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 122 programs | 122 | 317 s | 57.8% | 51.7% |
| **all** | | | **10960** | | **95.6%** | **91.9%** |

The other suites run 1726 statements and 1106 branches that the corpus does not.

### Changed since 6a1ba2fda14df99cca69d9fa34d860131ea3eae0 (merge base `6a1ba2fda14d`)

Changed statements: 484 of 534 run (90.6%); their branches: 186 of 218 taken (85.3%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/builtins.py` | 2008 | - |
| `src/pystachy_compiler/calls.py` | 675, 684, 700, 707 | 674->675, 683->684, 699->700, 705->707 |
| `src/pystachy_compiler/declarations.py` | 3859, 3863-3865, 3875, 3881 | 3858->3859, 3862->3863, 3869->3873, 3874->3875, 3877->3881 |
| `src/pystachy_compiler/expressions.py` | 1873 | 1872->1873 |
| `src/pystachy_compiler/interfaces.py` | 232, 236, 851, 862, 874, 876 | 231->232, 233->236, 850->851, 856->862, 871->874, 875->876 |
| `src/pystachy_compiler/ir_module.py` | 156 | 155->156 |
| `src/pystachy_compiler/lexer.py` | 349, 389 | 315->337, 348->349, 388->389, 582->583 |
| `src/pystachy_compiler/utils.py` | 90-95, 98-104, 107-110, 114-115, 118-123, 125, 128-129, 1318 | 99->100, 99->104, 107->108, 107->109, 114->exit, 114->115, 118->119, 118->125, 128->exit, 128->129, 1317->1318 |

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 1852 | 76 | 95.9% | 1554 | 91 | 94.1% | 95.1% | 95.0% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1018 | 36 | 96.5% | 420 | 40 | 90.5% | 94.7% | 94.7% |
| `src/pystachy_compiler/builtin_bases.py` | 424 | 25 | 94.1% | 222 | 27 | 87.8% | 92.0% | 92.0% |
| `src/pystachy_compiler/builtins.py` | 3481 | 165 | 95.3% | 2062 | 164 | 92.0% | 94.1% | 93.3% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 235 | 59 | 74.9% | 116 | 35 | 69.8% | 73.2% | 14.5% |
| `src/pystachy_compiler/callbacks.py` | 183 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 1793 | 62 | 96.5% | 1082 | 66 | 93.9% | 95.5% | 94.1% |
| `src/pystachy_compiler/class_proof.py` | 461 | 33 | 92.8% | 306 | 31 | 89.9% | 91.7% | 89.4% |
| `src/pystachy_compiler/class_values.py` | 683 | 24 | 96.5% | 336 | 27 | 92.0% | 95.0% | 95.0% |
| `src/pystachy_compiler/containers.py` | 1301 | 45 | 96.5% | 700 | 46 | 93.4% | 95.5% | 95.5% |
| `src/pystachy_compiler/conversions.py` | 420 | 13 | 96.9% | 266 | 11 | 95.9% | 96.5% | 96.5% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 203 | 0 | 100.0% | 142 | 6 | 95.8% | 98.3% | 66.7% |
| `src/pystachy_compiler/declarations.py` | 3206 | 179 | 94.4% | 2168 | 183 | 91.6% | 93.3% | 92.7% |
| `src/pystachy_compiler/diagnostics.py` | 185 | 35 | 81.1% | 60 | 19 | 68.3% | 78.0% | 78.0% |
| `src/pystachy_compiler/driver.py` | 1383 | 301 | 78.2% | 594 | 210 | 64.6% | 74.2% | 61.4% |
| `src/pystachy_compiler/dynamic.py` | 6198 | 309 | 95.0% | 2928 | 326 | 88.9% | 93.0% | 93.0% |
| `src/pystachy_compiler/dynamic_proof.py` | 337 | 5 | 98.5% | 188 | 4 | 97.9% | 98.3% | 92.0% |
| `src/pystachy_compiler/emission.py` | 1294 | 41 | 96.8% | 708 | 55 | 92.2% | 95.2% | 93.9% |
| `src/pystachy_compiler/exceptions.py` | 1515 | 50 | 96.7% | 736 | 45 | 93.9% | 95.8% | 95.8% |
| `src/pystachy_compiler/expressions.py` | 6079 | 165 | 97.3% | 3478 | 173 | 95.0% | 96.5% | 96.4% |
| `src/pystachy_compiler/flow.py` | 854 | 4 | 99.5% | 598 | 9 | 98.5% | 99.1% | 98.5% |
| `src/pystachy_compiler/frames.py` | 158 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 514 | 8 | 98.4% | 254 | 10 | 96.1% | 97.7% | 85.8% |
| `src/pystachy_compiler/gen.py` | 3573 | 3 | 99.9% | 6 | 0 | 100.0% | 99.9% | 99.8% |
| `src/pystachy_compiler/generators.py` | 1112 | 36 | 96.8% | 450 | 40 | 91.1% | 95.1% | 95.1% |
| `src/pystachy_compiler/interfaces.py` | 864 | 49 | 94.3% | 442 | 53 | 88.0% | 92.2% | 92.2% |
| `src/pystachy_compiler/ir.py` | 333 | 4 | 98.8% | 134 | 4 | 97.0% | 98.3% | 95.7% |
| `src/pystachy_compiler/ir_module.py` | 125 | 1 | 99.2% | 2 | 1 | 50.0% | 98.4% | 96.9% |
| `src/pystachy_compiler/ircheck.py` | 1081 | 32 | 97.0% | 812 | 33 | 95.9% | 96.6% | 86.3% |
| `src/pystachy_compiler/lexer.py` | 681 | 31 | 95.4% | 374 | 30 | 92.0% | 94.2% | 94.2% |
| `src/pystachy_compiler/llvm_abi.py` | 12 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/llvm_state.py` | 23 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/loader.py` | 5134 | 260 | 94.9% | 3238 | 286 | 91.2% | 93.5% | 93.3% |
| `src/pystachy_compiler/local_versions.py` | 60 | 0 | 100.0% | 40 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/lower_module.py` | 532 | 17 | 96.8% | 288 | 11 | 96.2% | 96.6% | 57.6% |
| `src/pystachy_compiler/lowering.py` | 579 | 2 | 99.7% | 336 | 4 | 98.8% | 99.3% | 98.8% |
| `src/pystachy_compiler/machine_ir.py` | 133 | 1 | 99.2% | 78 | 1 | 98.7% | 99.1% | 93.4% |
| `src/pystachy_compiler/memory_ir.py` | 47 | 5 | 89.4% | 24 | 5 | 79.2% | 85.9% | 69.0% |
| `src/pystachy_compiler/module.py` | 40 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/names.py` | 37 | 0 | 100.0% | 12 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/optimizations.py` | 1898 | 41 | 97.8% | 1110 | 51 | 95.4% | 96.9% | 96.5% |
| `src/pystachy_compiler/parser.py` | 2100 | 104 | 95.0% | 1172 | 102 | 91.3% | 93.7% | 93.7% |
| `src/pystachy_compiler/patterns.py` | 353 | 16 | 95.5% | 186 | 15 | 91.9% | 94.2% | 94.2% |
| `src/pystachy_compiler/pipeline.py` | 182 | 8 | 95.6% | 52 | 9 | 82.7% | 92.7% | 88.0% |
| `src/pystachy_compiler/program.py` | 2453 | 110 | 95.5% | 1690 | 128 | 92.4% | 94.3% | 94.1% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 3065 | 182 | 94.1% | 1570 | 176 | 88.8% | 92.3% | 92.2% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 413 | 3 | 99.3% | 140 | 3 | 97.9% | 98.9% | 98.9% |
| `src/pystachy_compiler/statements.py` | 2120 | 76 | 96.4% | 1174 | 83 | 92.9% | 95.2% | 95.1% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 130 | 0 | 100.0% | 78 | 2 | 97.4% | 99.0% | 95.7% |
| `src/pystachy_compiler/symbols.py` | 185 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/syntax.py` | 239 | 6 | 97.5% | 138 | 7 | 94.9% | 96.6% | 95.0% |
| `src/pystachy_compiler/templates.py` | 1367 | 58 | 95.8% | 828 | 74 | 91.1% | 94.0% | 94.0% |
| `src/pystachy_compiler/union_arithmetic.py` | 403 | 19 | 95.3% | 218 | 19 | 91.3% | 93.9% | 93.9% |
| `src/pystachy_compiler/union_proof.py` | 1111 | 26 | 97.7% | 814 | 39 | 95.2% | 96.6% | 91.8% |
| `src/pystachy_compiler/union_state.py` | 699 | 6 | 99.1% | 416 | 11 | 97.4% | 98.5% | 98.1% |
| `src/pystachy_compiler/unions.py` | 1049 | 42 | 96.0% | 540 | 45 | 91.7% | 94.5% | 94.5% |
| `src/pystachy_compiler/utils.py` | 1031 | 67 | 93.5% | 564 | 49 | 91.3% | 92.7% | 89.1% |
| `src/pystachy_compiler/variables.py` | 2235 | 120 | 94.6% | 1390 | 137 | 90.1% | 92.9% | 92.8% |
