## Hosted compiler coverage

Commit `642b4ebc0c3b6363bacc96719561f27430da4517`: statements **95.6%** (72436 of 75784) and branches **91.9%** (37489 of 40814); 94.3% together, coverage.py's total. 5 suites, 11943 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (16 shards) | 11563 passed, 0 failed | 11579 | 8755 s | 93.3% | 89.1% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 198 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 179 | 277 s | 44.0% | 36.7% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 668 s | 33.1% | 24.9% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 772 tests, OK | 9 | 203 s | 49.0% | 42.4% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 123 programs | 123 | 418 s | 56.9% | 50.9% |
| **all** | | | **11943** | | **95.6%** | **91.9%** |

The other suites run 1743 statements and 1118 branches that the corpus does not.

### Changed since 14d5413bbe96e0c993f7c6a1e4c77c6916a048e5 (merge base `14d5413bbe96`)

Changed statements: 690 of 737 run (93.6%); their branches: 338 of 380 taken (88.9%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/builtins.py` | 3367, 3557, 3570, 4141, 4148, 4163, 4165 | 534->536, 1059->1061, 3366->3367, 3556->3557, 3568->3570, 4140->4141, 4147->4148, 4162->4163, 4164->4165, 4166->4155 |
| `src/pystachy_compiler/calls.py` | - | 807->812 |
| `src/pystachy_compiler/diagnostics.py` | 358-359, 376, 388-390, 400-404, 406, 408-409, 416 | 375->376, 399->400, 400->401, 400->402, 402->403, 402->404, 405->406, 407->408, 415->416 |
| `src/pystachy_compiler/dynamic.py` | 3564 | 3563->3564 |
| `src/pystachy_compiler/exceptions.py` | 616 | 615->616 |
| `src/pystachy_compiler/expressions.py` | - | 7289->7291 |
| `src/pystachy_compiler/interfaces.py` | 1279, 1402, 1443-1444 | 1278->1279, 1294->1296, 1297->1299, 1300->1303, 1401->1402, 1442->1443, 1445->1453 |
| `src/pystachy_compiler/ir.py` | 225 | 224->225 |
| `src/pystachy_compiler/ircheck.py` | 1039-1042 | 1036->exit |
| `src/pystachy_compiler/lowering.py` | 359-360, 401 | 358->359, 359->357, 359->360, 361->354, 400->401 |
| `src/pystachy_compiler/machine_ir.py` | 75-78 | - |
| `src/pystachy_compiler/optimizations.py` | 66-69 | 63->exit |
| `src/pystachy_compiler/pipeline.py` | 240-241, 243 | 225->224, 240->241, 240->243 |
| `src/pystachy_compiler/variables.py` | - | 2361->2363 |

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 2213 | 91 | 95.9% | 1792 | 107 | 94.0% | 95.1% | 95.0% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1067 | 37 | 96.5% | 434 | 41 | 90.6% | 94.8% | 94.8% |
| `src/pystachy_compiler/builtin_bases.py` | 470 | 33 | 93.0% | 250 | 31 | 87.6% | 91.1% | 91.1% |
| `src/pystachy_compiler/builtins.py` | 3801 | 181 | 95.2% | 2268 | 184 | 91.9% | 94.0% | 93.3% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 235 | 59 | 74.9% | 116 | 35 | 69.8% | 73.2% | 14.5% |
| `src/pystachy_compiler/callbacks.py` | 184 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 2046 | 84 | 95.9% | 1190 | 84 | 92.9% | 94.8% | 93.5% |
| `src/pystachy_compiler/class_proof.py` | 465 | 33 | 92.9% | 308 | 31 | 89.9% | 91.7% | 90.6% |
| `src/pystachy_compiler/class_values.py` | 683 | 24 | 96.5% | 336 | 27 | 92.0% | 95.0% | 95.0% |
| `src/pystachy_compiler/containers.py` | 1353 | 47 | 96.5% | 724 | 49 | 93.2% | 95.4% | 95.4% |
| `src/pystachy_compiler/conversions.py` | 432 | 14 | 96.8% | 274 | 13 | 95.3% | 96.2% | 96.2% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 203 | 0 | 100.0% | 142 | 6 | 95.8% | 98.3% | 66.7% |
| `src/pystachy_compiler/declarations.py` | 3856 | 212 | 94.5% | 2584 | 222 | 91.4% | 93.3% | 92.6% |
| `src/pystachy_compiler/diagnostics.py` | 234 | 50 | 78.6% | 78 | 28 | 64.1% | 75.0% | 72.8% |
| `src/pystachy_compiler/driver.py` | 1410 | 304 | 78.4% | 598 | 211 | 64.7% | 74.4% | 61.8% |
| `src/pystachy_compiler/dynamic.py` | 6582 | 309 | 95.3% | 3078 | 330 | 89.3% | 93.4% | 93.4% |
| `src/pystachy_compiler/dynamic_proof.py` | 337 | 5 | 98.5% | 188 | 4 | 97.9% | 98.3% | 92.0% |
| `src/pystachy_compiler/emission.py` | 1335 | 43 | 96.8% | 728 | 58 | 92.0% | 95.1% | 93.9% |
| `src/pystachy_compiler/exceptions.py` | 1534 | 51 | 96.7% | 748 | 46 | 93.9% | 95.7% | 95.7% |
| `src/pystachy_compiler/expressions.py` | 6244 | 171 | 97.3% | 3580 | 180 | 95.0% | 96.4% | 96.4% |
| `src/pystachy_compiler/flow.py` | 861 | 4 | 99.5% | 606 | 8 | 98.7% | 99.2% | 98.6% |
| `src/pystachy_compiler/frames.py` | 162 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 515 | 8 | 98.4% | 254 | 10 | 96.1% | 97.7% | 85.8% |
| `src/pystachy_compiler/gen.py` | 3686 | 2 | 99.9% | 6 | 0 | 100.0% | 99.9% | 99.8% |
| `src/pystachy_compiler/generators.py` | 1137 | 36 | 96.8% | 458 | 39 | 91.5% | 95.3% | 95.3% |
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
| `src/pystachy_compiler/pipeline.py` | 195 | 11 | 94.4% | 60 | 13 | 78.3% | 90.6% | 86.3% |
| `src/pystachy_compiler/program.py` | 2569 | 107 | 95.8% | 1768 | 126 | 92.9% | 94.6% | 94.5% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 3077 | 180 | 94.2% | 1580 | 172 | 89.1% | 92.4% | 92.4% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 424 | 3 | 99.3% | 140 | 3 | 97.9% | 98.9% | 98.9% |
| `src/pystachy_compiler/statements.py` | 2273 | 81 | 96.4% | 1250 | 89 | 92.9% | 95.2% | 95.1% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 142 | 0 | 100.0% | 82 | 2 | 97.6% | 99.1% | 98.2% |
| `src/pystachy_compiler/symbols.py` | 243 | 3 | 98.8% | 36 | 3 | 91.7% | 97.8% | 97.8% |
| `src/pystachy_compiler/syntax.py` | 239 | 6 | 97.5% | 138 | 7 | 94.9% | 96.6% | 95.0% |
| `src/pystachy_compiler/templates.py` | 1467 | 66 | 95.5% | 890 | 81 | 90.9% | 93.8% | 93.8% |
| `src/pystachy_compiler/union_arithmetic.py` | 413 | 19 | 95.4% | 224 | 17 | 92.4% | 94.3% | 94.3% |
| `src/pystachy_compiler/union_proof.py` | 1117 | 26 | 97.7% | 818 | 39 | 95.2% | 96.6% | 92.0% |
| `src/pystachy_compiler/union_state.py` | 699 | 6 | 99.1% | 416 | 11 | 97.4% | 98.5% | 98.1% |
| `src/pystachy_compiler/unions.py` | 1106 | 40 | 96.4% | 564 | 45 | 92.0% | 94.9% | 94.9% |
| `src/pystachy_compiler/utils.py` | 1057 | 66 | 93.8% | 580 | 49 | 91.6% | 93.0% | 89.4% |
| `src/pystachy_compiler/variables.py` | 2582 | 169 | 93.5% | 1542 | 173 | 88.8% | 91.7% | 91.6% |
