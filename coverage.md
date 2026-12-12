## Hosted compiler coverage

Commit `6a1ba2fda14df99cca69d9fa34d860131ea3eae0`: statements **95.7%** (68142 of 71228) and branches **91.9%** (35345 of 38442); 94.4% together, coverage.py's total. 5 suites, 10920 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (16 shards) | 10543 passed, 0 failed | 10559 | 7862 s | 93.3% | 89.1% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 196 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 177 | 268 s | 44.9% | 37.5% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 728 s | 30.9% | 21.8% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 742 tests, OK | 9 | 147 s | 49.9% | 43.3% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 122 programs | 122 | 325 s | 57.9% | 51.8% |
| **all** | | | **10920** | | **95.7%** | **91.9%** |

The other suites run 1721 statements and 1102 branches that the corpus does not.

### Changed since 2ebef312185f1f2735243c9165af01291d4ae685 (merge base `2ebef312185f`)

Changed statements: 338 of 345 run (98.0%); their branches: 187 of 198 taken (94.4%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/analysis.py` | 229, 255, 265 | 228->229, 248->250, 254->255, 264->265 |
| `src/pystachy_compiler/generators.py` | 1477 | 1476->1477 |
| `src/pystachy_compiler/interfaces.py` | 613, 1040 | 718->721, 741->750, 804->806, 1039->1040 |
| `src/pystachy_compiler/statements.py` | 107 | 100->114, 106->107 |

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
| `src/pystachy_compiler/calls.py` | 1718 | 58 | 96.6% | 1056 | 62 | 94.1% | 95.7% | 94.2% |
| `src/pystachy_compiler/class_proof.py` | 461 | 33 | 92.8% | 306 | 31 | 89.9% | 91.7% | 89.4% |
| `src/pystachy_compiler/class_values.py` | 683 | 24 | 96.5% | 336 | 27 | 92.0% | 95.0% | 95.0% |
| `src/pystachy_compiler/containers.py` | 1300 | 45 | 96.5% | 700 | 46 | 93.4% | 95.5% | 95.5% |
| `src/pystachy_compiler/conversions.py` | 420 | 13 | 96.9% | 266 | 11 | 95.9% | 96.5% | 96.5% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 203 | 0 | 100.0% | 142 | 6 | 95.8% | 98.3% | 66.7% |
| `src/pystachy_compiler/declarations.py` | 3151 | 177 | 94.4% | 2142 | 181 | 91.5% | 93.2% | 92.7% |
| `src/pystachy_compiler/diagnostics.py` | 185 | 35 | 81.1% | 60 | 19 | 68.3% | 78.0% | 78.0% |
| `src/pystachy_compiler/driver.py` | 1383 | 301 | 78.2% | 594 | 210 | 64.6% | 74.2% | 61.4% |
| `src/pystachy_compiler/dynamic.py` | 6198 | 309 | 95.0% | 2928 | 327 | 88.8% | 93.0% | 93.0% |
| `src/pystachy_compiler/dynamic_proof.py` | 337 | 5 | 98.5% | 188 | 4 | 97.9% | 98.3% | 92.0% |
| `src/pystachy_compiler/emission.py` | 1294 | 41 | 96.8% | 708 | 55 | 92.2% | 95.2% | 93.9% |
| `src/pystachy_compiler/exceptions.py` | 1513 | 50 | 96.7% | 734 | 45 | 93.9% | 95.8% | 95.8% |
| `src/pystachy_compiler/expressions.py` | 6073 | 164 | 97.3% | 3474 | 172 | 95.0% | 96.5% | 96.4% |
| `src/pystachy_compiler/flow.py` | 854 | 4 | 99.5% | 598 | 9 | 98.5% | 99.1% | 98.5% |
| `src/pystachy_compiler/frames.py` | 158 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 508 | 8 | 98.4% | 252 | 10 | 96.0% | 97.6% | 85.7% |
| `src/pystachy_compiler/gen.py` | 3596 | 3 | 99.9% | 6 | 0 | 100.0% | 99.9% | 99.8% |
| `src/pystachy_compiler/generators.py` | 1112 | 36 | 96.8% | 450 | 40 | 91.1% | 95.1% | 95.1% |
| `src/pystachy_compiler/interfaces.py` | 822 | 43 | 94.8% | 406 | 47 | 88.4% | 92.7% | 92.7% |
| `src/pystachy_compiler/ir.py` | 329 | 4 | 98.8% | 126 | 4 | 96.8% | 98.2% | 95.6% |
| `src/pystachy_compiler/ircheck.py` | 1065 | 32 | 97.0% | 798 | 33 | 95.9% | 96.5% | 86.4% |
| `src/pystachy_compiler/lexer.py` | 661 | 29 | 95.6% | 364 | 27 | 92.6% | 94.5% | 94.5% |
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
| `src/pystachy_compiler/pipeline.py` | 181 | 8 | 95.6% | 52 | 9 | 82.7% | 92.7% | 88.0% |
| `src/pystachy_compiler/program.py` | 2453 | 110 | 95.5% | 1690 | 128 | 92.4% | 94.3% | 94.1% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 3065 | 182 | 94.1% | 1570 | 176 | 88.8% | 92.3% | 92.2% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 412 | 3 | 99.3% | 140 | 3 | 97.9% | 98.9% | 98.9% |
| `src/pystachy_compiler/statements.py` | 2119 | 76 | 96.4% | 1174 | 83 | 92.9% | 95.2% | 95.1% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 130 | 0 | 100.0% | 78 | 2 | 97.4% | 99.0% | 95.7% |
| `src/pystachy_compiler/symbols.py` | 185 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/syntax.py` | 239 | 6 | 97.5% | 138 | 7 | 94.9% | 96.6% | 95.0% |
| `src/pystachy_compiler/templates.py` | 1367 | 58 | 95.8% | 828 | 74 | 91.1% | 94.0% | 94.0% |
| `src/pystachy_compiler/union_arithmetic.py` | 403 | 19 | 95.3% | 218 | 19 | 91.3% | 93.9% | 93.9% |
| `src/pystachy_compiler/union_proof.py` | 1111 | 26 | 97.7% | 814 | 39 | 95.2% | 96.6% | 91.8% |
| `src/pystachy_compiler/union_state.py` | 699 | 6 | 99.1% | 416 | 11 | 97.4% | 98.5% | 98.1% |
| `src/pystachy_compiler/unions.py` | 1049 | 42 | 96.0% | 540 | 45 | 91.7% | 94.5% | 94.5% |
| `src/pystachy_compiler/utils.py` | 963 | 38 | 96.1% | 534 | 38 | 92.9% | 94.9% | 91.2% |
| `src/pystachy_compiler/variables.py` | 2235 | 120 | 94.6% | 1390 | 137 | 90.1% | 92.9% | 92.8% |
