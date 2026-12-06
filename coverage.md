## Hosted compiler coverage

Commit `211ce25a9f98d9b0864ba37af9e98baecd1877e8`: statements **95.6%** (64438 of 67393) and branches **91.9%** (33809 of 36782); 94.3% together, coverage.py's total. 5 suites, 10174 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (10 shards) | 9807 passed, 0 failed | 9817 | 6062 s | 93.1% | 88.9% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 196 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 177 | 219 s | 46.0% | 38.6% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 683 s | 31.4% | 22.3% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 741 tests, OK | 9 | 168 s | 51.2% | 44.5% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 118 programs | 118 | 295 s | 59.3% | 53.2% |
| **all** | | | **10174** | | **95.6%** | **91.9%** |

The other suites run 1713 statements and 1093 branches that the corpus does not.

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 1749 | 87 | 95.0% | 1476 | 97 | 93.4% | 94.3% | 94.2% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1006 | 37 | 96.3% | 418 | 41 | 90.2% | 94.5% | 94.5% |
| `src/pystachy_compiler/builtin_bases.py` | 424 | 25 | 94.1% | 222 | 27 | 87.8% | 92.0% | 92.0% |
| `src/pystachy_compiler/builtins.py` | 3295 | 153 | 95.4% | 1958 | 154 | 92.1% | 94.2% | 93.3% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 231 | 59 | 74.5% | 112 | 35 | 68.8% | 72.6% | 14.9% |
| `src/pystachy_compiler/callbacks.py` | 183 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 1679 | 57 | 96.6% | 1032 | 61 | 94.1% | 95.6% | 94.1% |
| `src/pystachy_compiler/class_proof.py` | 461 | 33 | 92.8% | 306 | 31 | 89.9% | 91.7% | 89.4% |
| `src/pystachy_compiler/class_values.py` | 559 | 25 | 95.5% | 282 | 29 | 89.7% | 93.6% | 93.6% |
| `src/pystachy_compiler/containers.py` | 1176 | 43 | 96.3% | 652 | 43 | 93.4% | 95.3% | 95.3% |
| `src/pystachy_compiler/conversions.py` | 406 | 10 | 97.5% | 254 | 8 | 96.9% | 97.3% | 97.3% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 203 | 0 | 100.0% | 142 | 6 | 95.8% | 98.3% | 66.7% |
| `src/pystachy_compiler/declarations.py` | 3083 | 174 | 94.4% | 2094 | 179 | 91.5% | 93.2% | 92.6% |
| `src/pystachy_compiler/diagnostics.py` | 98 | 8 | 91.8% | 22 | 1 | 95.5% | 92.5% | 92.5% |
| `src/pystachy_compiler/driver.py` | 1306 | 255 | 80.5% | 566 | 182 | 67.8% | 76.7% | 63.1% |
| `src/pystachy_compiler/dynamic.py` | 5578 | 315 | 94.4% | 2766 | 331 | 88.0% | 92.3% | 92.3% |
| `src/pystachy_compiler/dynamic_proof.py` | 337 | 5 | 98.5% | 188 | 4 | 97.9% | 98.3% | 92.0% |
| `src/pystachy_compiler/emission.py` | 1234 | 32 | 97.4% | 664 | 44 | 93.4% | 96.0% | 94.6% |
| `src/pystachy_compiler/exceptions.py` | 1511 | 51 | 96.6% | 734 | 46 | 93.7% | 95.7% | 95.7% |
| `src/pystachy_compiler/expressions.py` | 5998 | 174 | 97.1% | 3420 | 183 | 94.6% | 96.2% | 96.2% |
| `src/pystachy_compiler/flow.py` | 852 | 4 | 99.5% | 598 | 9 | 98.5% | 99.1% | 98.5% |
| `src/pystachy_compiler/frames.py` | 155 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 485 | 27 | 94.4% | 248 | 20 | 91.9% | 93.6% | 81.2% |
| `src/pystachy_compiler/gen.py` | 3404 | 3 | 99.9% | 4 | 0 | 100.0% | 99.9% | 99.7% |
| `src/pystachy_compiler/generators.py` | 1054 | 35 | 96.7% | 414 | 39 | 90.6% | 95.0% | 95.0% |
| `src/pystachy_compiler/ir.py` | 312 | 3 | 99.0% | 116 | 3 | 97.4% | 98.6% | 95.8% |
| `src/pystachy_compiler/ircheck.py` | 1016 | 32 | 96.9% | 762 | 33 | 95.7% | 96.3% | 86.4% |
| `src/pystachy_compiler/lexer.py` | 651 | 27 | 95.9% | 360 | 26 | 92.8% | 94.8% | 94.8% |
| `src/pystachy_compiler/llvm_abi.py` | 12 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/loader.py` | 5096 | 261 | 94.9% | 3220 | 287 | 91.1% | 93.4% | 93.2% |
| `src/pystachy_compiler/local_versions.py` | 60 | 0 | 100.0% | 40 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/lower_module.py` | 522 | 17 | 96.7% | 278 | 11 | 96.0% | 96.5% | 56.5% |
| `src/pystachy_compiler/lowering.py` | 581 | 2 | 99.7% | 336 | 4 | 98.8% | 99.3% | 98.8% |
| `src/pystachy_compiler/machine_ir.py` | 133 | 1 | 99.2% | 78 | 1 | 98.7% | 99.1% | 93.4% |
| `src/pystachy_compiler/memory_ir.py` | 47 | 5 | 89.4% | 24 | 5 | 79.2% | 85.9% | 69.0% |
| `src/pystachy_compiler/module.py` | 39 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/names.py` | 37 | 0 | 100.0% | 12 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/optimizations.py` | 1890 | 41 | 97.8% | 1104 | 50 | 95.5% | 97.0% | 96.5% |
| `src/pystachy_compiler/parser.py` | 2100 | 104 | 95.0% | 1172 | 102 | 91.3% | 93.7% | 93.7% |
| `src/pystachy_compiler/patterns.py` | 332 | 16 | 95.2% | 176 | 15 | 91.5% | 93.9% | 93.9% |
| `src/pystachy_compiler/pipeline.py` | 133 | 7 | 94.7% | 50 | 8 | 84.0% | 91.8% | 85.8% |
| `src/pystachy_compiler/program.py` | 2203 | 103 | 95.3% | 1610 | 115 | 92.9% | 94.3% | 94.2% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 2860 | 169 | 94.1% | 1504 | 175 | 88.4% | 92.1% | 92.0% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 408 | 3 | 99.3% | 140 | 3 | 97.9% | 98.9% | 98.9% |
| `src/pystachy_compiler/statements.py` | 2045 | 75 | 96.3% | 1132 | 81 | 92.8% | 95.1% | 95.0% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 130 | 0 | 100.0% | 78 | 2 | 97.4% | 99.0% | 95.7% |
| `src/pystachy_compiler/symbols.py` | 178 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/syntax.py` | 232 | 6 | 97.4% | 136 | 9 | 93.4% | 95.9% | 94.3% |
| `src/pystachy_compiler/templates.py` | 1111 | 48 | 95.7% | 664 | 57 | 91.4% | 94.1% | 94.1% |
| `src/pystachy_compiler/union_arithmetic.py` | 403 | 19 | 95.3% | 218 | 19 | 91.3% | 93.9% | 93.9% |
| `src/pystachy_compiler/union_proof.py` | 1111 | 26 | 97.7% | 814 | 39 | 95.2% | 96.6% | 91.7% |
| `src/pystachy_compiler/union_state.py` | 699 | 6 | 99.1% | 416 | 11 | 97.4% | 98.5% | 98.1% |
| `src/pystachy_compiler/unions.py` | 1003 | 44 | 95.6% | 522 | 46 | 91.2% | 94.1% | 94.1% |
| `src/pystachy_compiler/utils.py` | 954 | 37 | 96.1% | 526 | 37 | 93.0% | 95.0% | 91.2% |
| `src/pystachy_compiler/variables.py` | 2176 | 120 | 94.5% | 1354 | 136 | 90.0% | 92.7% | 92.6% |
