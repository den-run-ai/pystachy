## Hosted compiler coverage

Commit `858926c6cfc0f31bc816903d4dc7c4e0ba65c9d4`: statements **95.7%** (66042 of 69018) and branches **92.0%** (34337 of 37316); 94.4% together, coverage.py's total. 5 suites, 10493 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (16 shards) | 10118 passed, 0 failed | 10134 | 7883 s | 93.2% | 89.1% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 196 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 177 | 221 s | 45.4% | 38.1% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 690 s | 31.1% | 22.1% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 741 tests, OK | 9 | 169 s | 50.6% | 44.1% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 120 programs | 120 | 295 s | 58.7% | 52.7% |
| **all** | | | **10493** | | **95.7%** | **92.0%** |

The other suites run 1713 statements and 1094 branches that the corpus does not.

### Changed since de3ed9ca06474031bfc1635a891ff41310117dac (merge base `de3ed9ca0647`)

Changed statements: 528 of 555 run (95.1%); their branches: 248 of 280 taken (88.6%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/builtins.py` | 327, 332, 531-535, 2667, 2674 | 325->327, 331->332, 529->531, 531->532, 531->533, 2666->2667, 2673->2674 |
| `src/pystachy_compiler/class_values.py` | 209, 406 | 208->209, 212->210, 405->406 |
| `src/pystachy_compiler/dynamic.py` | 3418, 5580, 5592, 5594, 5601, 5631, 5993-5995, 5997, 7485-7486 | 3327->3339, 3417->3418, 5579->5580, 5591->5592, 5593->5594, 5600->5601, 5622->5625, 5630->5631, 5993->5994, 5993->5997, 5994->5995, 5994->5998, 7482->7485, 7485->7486, 7485->7489, 8324->8325 |
| `src/pystachy_compiler/functions.py` | - | 291->287 |
| `src/pystachy_compiler/program.py` | 1153, 1157 | 1152->1153, 1156->1157 |
| `src/pystachy_compiler/statements.py` | 2590 | 2589->2590 |
| `src/pystachy_compiler/variables.py` | 1982 | 1981->1982, 1993->1995 |

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 1769 | 71 | 96.0% | 1492 | 85 | 94.3% | 95.2% | 95.2% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1006 | 37 | 96.3% | 418 | 41 | 90.2% | 94.5% | 94.5% |
| `src/pystachy_compiler/builtin_bases.py` | 424 | 25 | 94.1% | 222 | 27 | 87.8% | 92.0% | 92.0% |
| `src/pystachy_compiler/builtins.py` | 3462 | 165 | 95.2% | 2048 | 164 | 92.0% | 94.0% | 93.2% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 233 | 59 | 74.7% | 114 | 35 | 69.3% | 72.9% | 14.7% |
| `src/pystachy_compiler/callbacks.py` | 183 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 1673 | 57 | 96.6% | 1030 | 61 | 94.1% | 95.6% | 94.1% |
| `src/pystachy_compiler/class_proof.py` | 461 | 33 | 92.8% | 306 | 31 | 89.9% | 91.7% | 89.4% |
| `src/pystachy_compiler/class_values.py` | 665 | 25 | 96.2% | 330 | 28 | 91.5% | 94.7% | 94.7% |
| `src/pystachy_compiler/containers.py` | 1184 | 43 | 96.4% | 656 | 43 | 93.4% | 95.3% | 95.3% |
| `src/pystachy_compiler/conversions.py` | 412 | 12 | 97.1% | 258 | 10 | 96.1% | 96.7% | 96.7% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 203 | 0 | 100.0% | 142 | 6 | 95.8% | 98.3% | 66.7% |
| `src/pystachy_compiler/declarations.py` | 3094 | 175 | 94.3% | 2106 | 179 | 91.5% | 93.2% | 92.7% |
| `src/pystachy_compiler/diagnostics.py` | 112 | 13 | 88.4% | 26 | 3 | 88.5% | 88.4% | 88.4% |
| `src/pystachy_compiler/driver.py` | 1327 | 266 | 80.0% | 560 | 183 | 67.3% | 76.2% | 62.8% |
| `src/pystachy_compiler/dynamic.py` | 6138 | 321 | 94.8% | 2908 | 335 | 88.5% | 92.7% | 92.7% |
| `src/pystachy_compiler/dynamic_proof.py` | 337 | 5 | 98.5% | 188 | 4 | 97.9% | 98.3% | 92.0% |
| `src/pystachy_compiler/emission.py` | 1251 | 41 | 96.7% | 680 | 55 | 91.9% | 95.0% | 93.7% |
| `src/pystachy_compiler/exceptions.py` | 1509 | 49 | 96.8% | 732 | 44 | 94.0% | 95.9% | 95.9% |
| `src/pystachy_compiler/expressions.py` | 6033 | 169 | 97.2% | 3444 | 177 | 94.9% | 96.3% | 96.3% |
| `src/pystachy_compiler/flow.py` | 852 | 4 | 99.5% | 598 | 9 | 98.5% | 99.1% | 98.5% |
| `src/pystachy_compiler/frames.py` | 157 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 505 | 8 | 98.4% | 250 | 10 | 96.0% | 97.6% | 85.6% |
| `src/pystachy_compiler/gen.py` | 3455 | 3 | 99.9% | 4 | 0 | 100.0% | 99.9% | 99.7% |
| `src/pystachy_compiler/generators.py` | 1080 | 35 | 96.8% | 428 | 39 | 90.9% | 95.1% | 95.1% |
| `src/pystachy_compiler/ir.py` | 312 | 3 | 99.0% | 116 | 3 | 97.4% | 98.6% | 95.8% |
| `src/pystachy_compiler/ircheck.py` | 1016 | 32 | 96.9% | 762 | 33 | 95.7% | 96.3% | 86.4% |
| `src/pystachy_compiler/lexer.py` | 651 | 27 | 95.9% | 360 | 26 | 92.8% | 94.8% | 94.8% |
| `src/pystachy_compiler/llvm_abi.py` | 12 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/llvm_state.py` | 23 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/loader.py` | 5109 | 262 | 94.9% | 3232 | 288 | 91.1% | 93.4% | 93.2% |
| `src/pystachy_compiler/local_versions.py` | 60 | 0 | 100.0% | 40 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/lower_module.py` | 526 | 17 | 96.8% | 282 | 11 | 96.1% | 96.5% | 56.9% |
| `src/pystachy_compiler/lowering.py` | 579 | 2 | 99.7% | 336 | 4 | 98.8% | 99.3% | 98.8% |
| `src/pystachy_compiler/machine_ir.py` | 133 | 1 | 99.2% | 78 | 1 | 98.7% | 99.1% | 93.4% |
| `src/pystachy_compiler/memory_ir.py` | 47 | 5 | 89.4% | 24 | 5 | 79.2% | 85.9% | 69.0% |
| `src/pystachy_compiler/module.py` | 40 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/names.py` | 37 | 0 | 100.0% | 12 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/optimizations.py` | 1890 | 41 | 97.8% | 1104 | 50 | 95.5% | 97.0% | 96.5% |
| `src/pystachy_compiler/parser.py` | 2100 | 104 | 95.0% | 1172 | 102 | 91.3% | 93.7% | 93.7% |
| `src/pystachy_compiler/patterns.py` | 353 | 16 | 95.5% | 186 | 15 | 91.9% | 94.2% | 94.2% |
| `src/pystachy_compiler/pipeline.py` | 173 | 7 | 96.0% | 50 | 8 | 84.0% | 93.3% | 88.3% |
| `src/pystachy_compiler/program.py` | 2365 | 108 | 95.4% | 1636 | 120 | 92.7% | 94.3% | 94.2% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 3055 | 182 | 94.0% | 1568 | 176 | 88.8% | 92.3% | 92.2% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 411 | 3 | 99.3% | 140 | 3 | 97.9% | 98.9% | 98.9% |
| `src/pystachy_compiler/statements.py` | 2071 | 75 | 96.4% | 1140 | 81 | 92.9% | 95.1% | 95.0% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 130 | 0 | 100.0% | 78 | 2 | 97.4% | 99.0% | 95.7% |
| `src/pystachy_compiler/symbols.py` | 176 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/syntax.py` | 232 | 6 | 97.4% | 136 | 9 | 93.4% | 95.9% | 94.3% |
| `src/pystachy_compiler/templates.py` | 1112 | 47 | 95.8% | 664 | 56 | 91.6% | 94.2% | 94.2% |
| `src/pystachy_compiler/union_arithmetic.py` | 403 | 19 | 95.3% | 218 | 19 | 91.3% | 93.9% | 93.9% |
| `src/pystachy_compiler/union_proof.py` | 1111 | 26 | 97.7% | 814 | 39 | 95.2% | 96.6% | 91.8% |
| `src/pystachy_compiler/union_state.py` | 699 | 6 | 99.1% | 416 | 11 | 97.4% | 98.5% | 98.1% |
| `src/pystachy_compiler/unions.py` | 1042 | 42 | 96.0% | 534 | 45 | 91.6% | 94.5% | 94.5% |
| `src/pystachy_compiler/utils.py` | 963 | 38 | 96.1% | 534 | 38 | 92.9% | 94.9% | 91.2% |
| `src/pystachy_compiler/variables.py` | 2210 | 120 | 94.6% | 1376 | 137 | 90.0% | 92.8% | 92.7% |
