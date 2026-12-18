## Hosted compiler coverage

Commit `ed46e3f8d9e22c5d401640e84db070647ed7256f`: statements **95.6%** (70386 of 73645) and branches **91.8%** (36419 of 39660); 94.3% together, coverage.py's total. 5 suites, 11457 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (16 shards) | 11077 passed, 0 failed | 11093 | 8681 s | 93.2% | 89.0% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 198 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 179 | 235 s | 44.6% | 37.2% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 563 s | 30.6% | 21.4% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 753 tests, OK | 9 | 111 s | 49.4% | 42.8% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 123 programs | 123 | 327 s | 57.4% | 51.3% |
| **all** | | | **11457** | | **95.6%** | **91.8%** |

The other suites run 1727 statements and 1107 branches that the corpus does not.

### Changed since 610280146e97e137899d382802548dbed880f142 (merge base `610280146e97`)

Changed statements: 451 of 463 run (97.4%); their branches: 239 of 256 taken (93.4%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/builtins.py` | - | 2331->2332 |
| `src/pystachy_compiler/containers.py` | 1752-1753 | 1728->1733, 1744->1747, 1751->1752 |
| `src/pystachy_compiler/conversions.py` | - | 560->561 |
| `src/pystachy_compiler/declarations.py` | 1594, 3258, 3745, 4166, 4168, 4174 | 1593->1594, 3257->3258, 3744->3745, 3958->3962, 4165->4166, 4167->4168, 4173->4174 |
| `src/pystachy_compiler/dynamic.py` | 6157, 7945 | - |
| `src/pystachy_compiler/generators.py` | - | 120->exit |
| `src/pystachy_compiler/program.py` | 2850, 2878 | 2825->2824, 2849->2850, 2877->2878, 3056->3055 |

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 2028 | 76 | 96.3% | 1660 | 91 | 94.5% | 95.5% | 95.4% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1042 | 36 | 96.5% | 424 | 40 | 90.6% | 94.8% | 94.8% |
| `src/pystachy_compiler/builtin_bases.py` | 470 | 33 | 93.0% | 250 | 31 | 87.6% | 91.1% | 91.1% |
| `src/pystachy_compiler/builtins.py` | 3521 | 164 | 95.3% | 2078 | 163 | 92.2% | 94.2% | 93.4% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 235 | 59 | 74.9% | 116 | 35 | 69.8% | 73.2% | 14.5% |
| `src/pystachy_compiler/callbacks.py` | 183 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 1971 | 82 | 95.8% | 1156 | 81 | 93.0% | 94.8% | 93.4% |
| `src/pystachy_compiler/class_proof.py` | 461 | 33 | 92.8% | 306 | 31 | 89.9% | 91.7% | 89.4% |
| `src/pystachy_compiler/class_values.py` | 683 | 24 | 96.5% | 336 | 27 | 92.0% | 95.0% | 95.0% |
| `src/pystachy_compiler/containers.py` | 1350 | 47 | 96.5% | 722 | 49 | 93.2% | 95.4% | 95.4% |
| `src/pystachy_compiler/conversions.py` | 426 | 15 | 96.5% | 268 | 13 | 95.1% | 96.0% | 96.0% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 203 | 0 | 100.0% | 142 | 6 | 95.8% | 98.3% | 66.7% |
| `src/pystachy_compiler/declarations.py` | 3569 | 209 | 94.1% | 2388 | 217 | 90.9% | 92.8% | 92.4% |
| `src/pystachy_compiler/diagnostics.py` | 185 | 35 | 81.1% | 60 | 19 | 68.3% | 78.0% | 78.0% |
| `src/pystachy_compiler/driver.py` | 1383 | 301 | 78.2% | 594 | 210 | 64.6% | 74.2% | 61.4% |
| `src/pystachy_compiler/dynamic.py` | 6406 | 308 | 95.2% | 3014 | 329 | 89.1% | 93.2% | 93.2% |
| `src/pystachy_compiler/dynamic_proof.py` | 337 | 5 | 98.5% | 188 | 4 | 97.9% | 98.3% | 92.0% |
| `src/pystachy_compiler/emission.py` | 1325 | 42 | 96.8% | 724 | 57 | 92.1% | 95.2% | 94.0% |
| `src/pystachy_compiler/exceptions.py` | 1522 | 50 | 96.7% | 740 | 45 | 93.9% | 95.8% | 95.8% |
| `src/pystachy_compiler/expressions.py` | 6197 | 171 | 97.2% | 3550 | 179 | 95.0% | 96.4% | 96.4% |
| `src/pystachy_compiler/flow.py` | 854 | 4 | 99.5% | 598 | 9 | 98.5% | 99.1% | 98.5% |
| `src/pystachy_compiler/frames.py` | 162 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 515 | 8 | 98.4% | 254 | 10 | 96.1% | 97.7% | 85.8% |
| `src/pystachy_compiler/gen.py` | 3636 | 2 | 99.9% | 6 | 0 | 100.0% | 99.9% | 99.8% |
| `src/pystachy_compiler/generators.py` | 1121 | 36 | 96.8% | 452 | 41 | 90.9% | 95.1% | 95.1% |
| `src/pystachy_compiler/interfaces.py` | 879 | 50 | 94.3% | 450 | 54 | 88.0% | 92.2% | 92.2% |
| `src/pystachy_compiler/ir.py` | 370 | 6 | 98.4% | 160 | 6 | 96.2% | 97.7% | 95.1% |
| `src/pystachy_compiler/ir_module.py` | 127 | 1 | 99.2% | 2 | 1 | 50.0% | 98.4% | 96.9% |
| `src/pystachy_compiler/ircheck.py` | 1083 | 32 | 97.0% | 814 | 33 | 95.9% | 96.6% | 86.2% |
| `src/pystachy_compiler/lexer.py` | 681 | 31 | 95.4% | 374 | 30 | 92.0% | 94.2% | 94.2% |
| `src/pystachy_compiler/llvm_abi.py` | 12 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/llvm_state.py` | 25 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/loader.py` | 5155 | 261 | 94.9% | 3248 | 287 | 91.2% | 93.5% | 93.3% |
| `src/pystachy_compiler/local_versions.py` | 60 | 0 | 100.0% | 40 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/lower_module.py` | 539 | 17 | 96.8% | 292 | 11 | 96.2% | 96.6% | 58.1% |
| `src/pystachy_compiler/lowering.py` | 611 | 2 | 99.7% | 348 | 4 | 98.9% | 99.4% | 98.9% |
| `src/pystachy_compiler/machine_ir.py` | 133 | 1 | 99.2% | 78 | 1 | 98.7% | 99.1% | 93.4% |
| `src/pystachy_compiler/memory_ir.py` | 47 | 5 | 89.4% | 24 | 5 | 79.2% | 85.9% | 69.0% |
| `src/pystachy_compiler/module.py` | 41 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/names.py` | 37 | 0 | 100.0% | 12 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/optimizations.py` | 1899 | 41 | 97.8% | 1110 | 51 | 95.4% | 96.9% | 96.5% |
| `src/pystachy_compiler/parser.py` | 2100 | 104 | 95.0% | 1172 | 102 | 91.3% | 93.7% | 93.7% |
| `src/pystachy_compiler/patterns.py` | 467 | 22 | 95.3% | 254 | 21 | 91.7% | 94.0% | 94.0% |
| `src/pystachy_compiler/pipeline.py` | 185 | 9 | 95.1% | 54 | 10 | 81.5% | 92.1% | 87.4% |
| `src/pystachy_compiler/program.py` | 2566 | 109 | 95.8% | 1766 | 129 | 92.7% | 94.5% | 94.4% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 3071 | 182 | 94.1% | 1574 | 176 | 88.8% | 92.3% | 92.2% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 421 | 3 | 99.3% | 140 | 3 | 97.9% | 98.9% | 98.9% |
| `src/pystachy_compiler/statements.py` | 2220 | 83 | 96.3% | 1230 | 91 | 92.6% | 95.0% | 94.9% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 130 | 0 | 100.0% | 78 | 2 | 97.4% | 99.0% | 95.7% |
| `src/pystachy_compiler/symbols.py` | 237 | 4 | 98.3% | 36 | 4 | 88.9% | 97.1% | 97.1% |
| `src/pystachy_compiler/syntax.py` | 239 | 6 | 97.5% | 138 | 7 | 94.9% | 96.6% | 95.0% |
| `src/pystachy_compiler/templates.py` | 1384 | 58 | 95.8% | 842 | 74 | 91.2% | 94.1% | 94.1% |
| `src/pystachy_compiler/union_arithmetic.py` | 413 | 19 | 95.4% | 224 | 17 | 92.4% | 94.3% | 94.3% |
| `src/pystachy_compiler/union_proof.py` | 1111 | 26 | 97.7% | 814 | 39 | 95.2% | 96.6% | 91.8% |
| `src/pystachy_compiler/union_state.py` | 699 | 6 | 99.1% | 416 | 11 | 97.4% | 98.5% | 98.1% |
| `src/pystachy_compiler/unions.py` | 1079 | 41 | 96.2% | 554 | 45 | 91.9% | 94.7% | 94.7% |
| `src/pystachy_compiler/utils.py` | 1033 | 67 | 93.5% | 564 | 49 | 91.3% | 92.7% | 89.1% |
| `src/pystachy_compiler/variables.py` | 2354 | 162 | 93.1% | 1458 | 163 | 88.8% | 91.5% | 91.4% |
