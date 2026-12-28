## Hosted compiler coverage

Commit `6ec368fbf7d832634fb6ac8cdefa89749ded4088`: statements **94.2%** (73287 of 77834) and branches **90.0%** (37976 of 42202); 92.7% together, coverage.py's total. 5 suites, 12040 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (16 shards) | 11660 passed, 0 failed | 11676 | 8460 s | 91.9% | 87.3% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 198 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 179 | 304 s | 43.5% | 36.0% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 704 s | 32.7% | 24.3% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 796 tests, OK | 9 | 168 s | 48.5% | 41.8% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 123 programs | 123 | 489 s | 56.0% | 49.7% |
| **all** | | | **12040** | | **94.2%** | **90.0%** |

The other suites run 1771 statements and 1149 branches that the corpus does not.

### Changed since 15e511db47e39172e36f6a835d041f14267788fd (merge base `15e511db47e3`)

Changed statements: 336 of 343 run (98.0%); their branches: 244 of 258 taken (94.6%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/class_proof.py` | 184 | 175->174, 183->184 |
| `src/pystachy_compiler/emission.py` | - | 889->872, 890->889 |
| `src/pystachy_compiler/functions.py` | - | 469->465 |
| `src/pystachy_compiler/generators.py` | 1566, 1590, 1609, 1615, 1623, 1664 | 1565->1566, 1587->1590, 1588->1587, 1608->1609, 1614->1615, 1616->1623, 1663->1664, 1719->1728 |
| `src/pystachy_compiler/union_proof.py` | - | 662->657 |

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 2233 | 91 | 95.9% | 1808 | 107 | 94.1% | 95.1% | 95.1% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1067 | 37 | 96.5% | 434 | 41 | 90.6% | 94.8% | 94.8% |
| `src/pystachy_compiler/builtin_bases.py` | 470 | 33 | 93.0% | 250 | 31 | 87.6% | 91.1% | 91.1% |
| `src/pystachy_compiler/builtins.py` | 3861 | 183 | 95.3% | 2298 | 187 | 91.9% | 94.0% | 93.3% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 235 | 59 | 74.9% | 116 | 35 | 69.8% | 73.2% | 14.5% |
| `src/pystachy_compiler/callbacks.py` | 184 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 2046 | 84 | 95.9% | 1190 | 84 | 92.9% | 94.8% | 93.5% |
| `src/pystachy_compiler/class_proof.py` | 502 | 34 | 93.2% | 346 | 33 | 90.5% | 92.1% | 91.0% |
| `src/pystachy_compiler/class_values.py` | 683 | 24 | 96.5% | 336 | 27 | 92.0% | 95.0% | 95.0% |
| `src/pystachy_compiler/containers.py` | 1353 | 46 | 96.6% | 724 | 47 | 93.5% | 95.5% | 95.5% |
| `src/pystachy_compiler/conversions.py` | 432 | 14 | 96.8% | 274 | 13 | 95.3% | 96.2% | 96.2% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 283 | 0 | 100.0% | 192 | 3 | 98.4% | 99.4% | 70.9% |
| `src/pystachy_compiler/declarations.py` | 3896 | 212 | 94.6% | 2610 | 222 | 91.5% | 93.3% | 92.6% |
| `src/pystachy_compiler/diagnostics.py` | 334 | 109 | 67.4% | 128 | 69 | 46.1% | 61.5% | 60.0% |
| `src/pystachy_compiler/driver.py` | 2678 | 1425 | 46.8% | 1452 | 1051 | 27.6% | 40.0% | 33.9% |
| `src/pystachy_compiler/dynamic.py` | 6592 | 309 | 95.3% | 3084 | 331 | 89.3% | 93.4% | 93.4% |
| `src/pystachy_compiler/dynamic_proof.py` | 337 | 5 | 98.5% | 188 | 4 | 97.9% | 98.3% | 92.0% |
| `src/pystachy_compiler/emission.py` | 1343 | 43 | 96.8% | 736 | 60 | 91.8% | 95.0% | 93.9% |
| `src/pystachy_compiler/exceptions.py` | 1534 | 51 | 96.7% | 748 | 46 | 93.9% | 95.7% | 95.7% |
| `src/pystachy_compiler/expressions.py` | 6252 | 176 | 97.2% | 3584 | 182 | 94.9% | 96.4% | 96.3% |
| `src/pystachy_compiler/flow.py` | 861 | 4 | 99.5% | 606 | 8 | 98.7% | 99.2% | 98.6% |
| `src/pystachy_compiler/frames.py` | 162 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 526 | 9 | 98.3% | 264 | 12 | 95.5% | 97.3% | 85.8% |
| `src/pystachy_compiler/gen.py` | 3688 | 2 | 99.9% | 6 | 0 | 100.0% | 99.9% | 99.8% |
| `src/pystachy_compiler/generators.py` | 1275 | 43 | 96.6% | 560 | 47 | 91.6% | 95.1% | 95.1% |
| `src/pystachy_compiler/interfaces.py` | 1073 | 57 | 94.7% | 554 | 64 | 88.4% | 92.6% | 92.6% |
| `src/pystachy_compiler/ir.py` | 380 | 7 | 98.2% | 164 | 7 | 95.7% | 97.4% | 94.9% |
| `src/pystachy_compiler/ir_module.py` | 129 | 1 | 99.2% | 2 | 1 | 50.0% | 98.5% | 96.9% |
| `src/pystachy_compiler/ircheck.py` | 1100 | 36 | 96.7% | 820 | 34 | 95.9% | 96.4% | 85.8% |
| `src/pystachy_compiler/lexer.py` | 681 | 31 | 95.4% | 374 | 30 | 92.0% | 94.2% | 94.2% |
| `src/pystachy_compiler/llvm_abi.py` | 12 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/llvm_state.py` | 25 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/loader.py` | 5179 | 261 | 95.0% | 3262 | 286 | 91.2% | 93.5% | 93.3% |
| `src/pystachy_compiler/local_versions.py` | 60 | 0 | 100.0% | 40 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/lower_module.py` | 539 | 17 | 96.8% | 292 | 11 | 96.2% | 96.6% | 58.1% |
| `src/pystachy_compiler/lowering.py` | 759 | 5 | 99.3% | 452 | 9 | 98.0% | 98.8% | 98.4% |
| `src/pystachy_compiler/machine_ir.py` | 142 | 5 | 96.5% | 80 | 1 | 98.8% | 97.3% | 89.2% |
| `src/pystachy_compiler/memory_ir.py` | 47 | 5 | 89.4% | 24 | 5 | 79.2% | 85.9% | 69.0% |
| `src/pystachy_compiler/module.py` | 41 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/names.py` | 37 | 0 | 100.0% | 12 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/optimizations.py` | 1913 | 45 | 97.6% | 1116 | 52 | 95.3% | 96.8% | 96.1% |
| `src/pystachy_compiler/parser.py` | 2100 | 104 | 95.0% | 1172 | 102 | 91.3% | 93.7% | 93.7% |
| `src/pystachy_compiler/patterns.py` | 467 | 22 | 95.3% | 254 | 21 | 91.7% | 94.0% | 94.0% |
| `src/pystachy_compiler/pipeline.py` | 206 | 13 | 93.7% | 72 | 15 | 79.2% | 89.9% | 80.9% |
| `src/pystachy_compiler/program.py` | 2569 | 107 | 95.8% | 1768 | 126 | 92.9% | 94.6% | 94.5% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 3077 | 180 | 94.2% | 1580 | 172 | 89.1% | 92.4% | 92.4% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 427 | 3 | 99.3% | 140 | 3 | 97.9% | 98.9% | 98.9% |
| `src/pystachy_compiler/statements.py` | 2279 | 83 | 96.4% | 1256 | 91 | 92.8% | 95.1% | 95.0% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 142 | 0 | 100.0% | 82 | 2 | 97.6% | 99.1% | 98.2% |
| `src/pystachy_compiler/symbols.py` | 245 | 3 | 98.8% | 36 | 3 | 91.7% | 97.9% | 97.9% |
| `src/pystachy_compiler/syntax.py` | 239 | 6 | 97.5% | 138 | 7 | 94.9% | 96.6% | 95.0% |
| `src/pystachy_compiler/templates.py` | 1476 | 66 | 95.5% | 898 | 81 | 91.0% | 93.8% | 93.8% |
| `src/pystachy_compiler/union_arithmetic.py` | 413 | 19 | 95.4% | 224 | 17 | 92.4% | 94.3% | 94.3% |
| `src/pystachy_compiler/union_proof.py` | 1255 | 26 | 97.9% | 936 | 39 | 95.8% | 97.0% | 92.4% |
| `src/pystachy_compiler/union_state.py` | 786 | 6 | 99.2% | 458 | 11 | 97.6% | 98.6% | 97.7% |
| `src/pystachy_compiler/unions.py` | 1106 | 40 | 96.4% | 564 | 45 | 92.0% | 94.9% | 94.9% |
| `src/pystachy_compiler/utils.py` | 1059 | 66 | 93.8% | 582 | 49 | 91.6% | 93.0% | 89.5% |
| `src/pystachy_compiler/variables.py` | 2592 | 169 | 93.5% | 1548 | 174 | 88.8% | 91.7% | 91.6% |
