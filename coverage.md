## Hosted compiler coverage

Commit `d3ee86c9019b90f00b0fc0f2d4d71607371ee752`: statements **95.6%** (67633 of 70728) and branches **91.9%** (35061 of 38166); 94.3% together, coverage.py's total. 5 suites, 10757 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (16 shards) | 10380 passed, 0 failed | 10396 | 7223 s | 93.2% | 89.0% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 196 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 177 | 317 s | 45.1% | 37.6% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 493 s | 31.0% | 21.9% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 742 tests, OK | 9 | 119 s | 50.1% | 43.6% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 122 programs | 122 | 507 s | 58.1% | 52.0% |
| **all** | | | **10757** | | **95.6%** | **91.9%** |

The other suites run 1721 statements and 1102 branches that the corpus does not.

### Changed since f71657cf1a7ddc03b5689f92b1a4725770590e7e (merge base `f71657cf1a7d`)

Changed statements: 1424 of 1544 run (92.2%); their branches: 649 of 778 taken (83.4%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/analysis.py` | 1387, 1390 | 1386->1387, 1389->1390 |
| `src/pystachy_compiler/calls.py` | 419 | 418->419 |
| `src/pystachy_compiler/conversions.py` | 269 | 268->269 |
| `src/pystachy_compiler/declarations.py` | 518 | 517->518 |
| `src/pystachy_compiler/diagnostics.py` | 132, 163, 191-194, 196, 199-201 | 190->191, 192->193, 192->197, 193->192, 193->194, 195->196, 198->199 |
| `src/pystachy_compiler/driver.py` | 364-366, 1106-1130, 1190, 1315-1316, 1347-1349 | 362->364, 367->371, 1107->1108, 1107->1125, 1109->1110, 1109->1111, 1111->1107, 1111->1112, 1112->1111, 1112->1113, 1114->1115, 1114->1117, 1117->1118, 1117->1119, 1119->1120, 1119->1121, 1121->1122, 1121->1123, 1123->1112, 1123->1124, 1126->1127, 1126->1130, 1127->1126, 1127->1128, 1189->1190, 1314->1315, 1315->1316, 1315->1317, 1346->1347 |
| `src/pystachy_compiler/dynamic.py` | 8210 | 8209->8210 |
| `src/pystachy_compiler/emission.py` | 1200 | 1199->1200 |
| `src/pystachy_compiler/exceptions.py` | 1589 | 1588->1589 |
| `src/pystachy_compiler/expressions.py` | 561 | 169->exit, 560->561 |
| `src/pystachy_compiler/interfaces.py` | 104, 108, 113, 115, 117, 121, 124, 128, 130, 144-145, 169, 188, 222, 227, 277, 342, 374, 393, 397, 399, 430, 517, 652, 657, 703, 705, 707, 709, 722-728, 750, 756, 766, 787, 805-806, 835, 880, 916 | 103->104, 107->108, 112->113, 114->115, 116->117, 120->121, 123->124, 127->128, 129->130, 143->144, 153->152, 168->169, 187->188, 200->199, 221->222, 226->227, 259->258, 262->258, 276->277, 295->294, 305->304, 325->323, 332->exit, 341->342, 373->374, 392->393, 396->397, 398->399, 429->430, 516->517, 641->643, 651->652, 656->657, 702->703, 704->705, 706->707, 708->709, 720->722, 722->723, 722->724, 724->725, 724->726, 726->727, 726->728, 749->750, 765->766, 786->787, 795->798, 800->803, 804->805, 834->835, 879->880, 915->916 |
| `src/pystachy_compiler/lexer.py` | 378-379 | 377->378 |
| `src/pystachy_compiler/loader.py` | - | 4102->4105 |
| `src/pystachy_compiler/program.py` | 2777-2779 | 509->515, 2776->2777, 2777->2778, 2777->2779 |
| `src/pystachy_compiler/templates.py` | 971, 1019, 1038, 1396, 1398-1399, 1401-1402, 1416, 1452, 1457, 1475, 1478, 1510, 1557, 1560, 1585 | 1004->1005, 1018->1019, 1035->1038, 1042->1044, 1395->1396, 1397->1398, 1398->1399, 1398->1400, 1400->1401, 1401->1402, 1401->1403, 1415->1416, 1451->1452, 1456->1457, 1465->1467, 1470->1469, 1474->1475, 1477->1478, 1486->1473, 1508->1510, 1550->1549, 1556->1557, 1559->1560, 1584->1585 |

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 1799 | 73 | 95.9% | 1514 | 87 | 94.3% | 95.2% | 95.1% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1018 | 36 | 96.5% | 420 | 40 | 90.5% | 94.7% | 94.7% |
| `src/pystachy_compiler/builtin_bases.py` | 424 | 25 | 94.1% | 222 | 27 | 87.8% | 92.0% | 92.0% |
| `src/pystachy_compiler/builtins.py` | 3473 | 165 | 95.2% | 2054 | 164 | 92.0% | 94.0% | 93.3% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 235 | 59 | 74.9% | 116 | 35 | 69.8% | 73.2% | 14.5% |
| `src/pystachy_compiler/callbacks.py` | 183 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 1702 | 58 | 96.6% | 1044 | 62 | 94.1% | 95.6% | 94.1% |
| `src/pystachy_compiler/class_proof.py` | 461 | 33 | 92.8% | 306 | 31 | 89.9% | 91.7% | 89.4% |
| `src/pystachy_compiler/class_values.py` | 665 | 24 | 96.4% | 330 | 27 | 91.8% | 94.9% | 94.9% |
| `src/pystachy_compiler/containers.py` | 1191 | 43 | 96.4% | 662 | 43 | 93.5% | 95.4% | 95.4% |
| `src/pystachy_compiler/conversions.py` | 420 | 13 | 96.9% | 266 | 11 | 95.9% | 96.5% | 96.5% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 203 | 0 | 100.0% | 142 | 6 | 95.8% | 98.3% | 66.7% |
| `src/pystachy_compiler/declarations.py` | 3151 | 177 | 94.4% | 2142 | 181 | 91.5% | 93.2% | 92.7% |
| `src/pystachy_compiler/diagnostics.py` | 185 | 35 | 81.1% | 60 | 19 | 68.3% | 78.0% | 78.0% |
| `src/pystachy_compiler/driver.py` | 1383 | 301 | 78.2% | 594 | 210 | 64.6% | 74.2% | 61.4% |
| `src/pystachy_compiler/dynamic.py` | 6198 | 319 | 94.9% | 2928 | 334 | 88.6% | 92.8% | 92.8% |
| `src/pystachy_compiler/dynamic_proof.py` | 337 | 5 | 98.5% | 188 | 4 | 97.9% | 98.3% | 92.0% |
| `src/pystachy_compiler/emission.py` | 1294 | 41 | 96.8% | 708 | 55 | 92.2% | 95.2% | 93.9% |
| `src/pystachy_compiler/exceptions.py` | 1513 | 50 | 96.7% | 734 | 45 | 93.9% | 95.8% | 95.8% |
| `src/pystachy_compiler/expressions.py` | 6067 | 166 | 97.3% | 3470 | 175 | 95.0% | 96.4% | 96.4% |
| `src/pystachy_compiler/flow.py` | 854 | 4 | 99.5% | 598 | 9 | 98.5% | 99.1% | 98.5% |
| `src/pystachy_compiler/frames.py` | 158 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 506 | 8 | 98.4% | 250 | 10 | 96.0% | 97.6% | 85.6% |
| `src/pystachy_compiler/gen.py` | 3580 | 3 | 99.9% | 6 | 0 | 100.0% | 99.9% | 99.7% |
| `src/pystachy_compiler/generators.py` | 1080 | 35 | 96.8% | 428 | 39 | 90.9% | 95.1% | 95.1% |
| `src/pystachy_compiler/interfaces.py` | 640 | 45 | 93.0% | 304 | 53 | 82.6% | 89.6% | 89.6% |
| `src/pystachy_compiler/ir.py` | 329 | 4 | 98.8% | 126 | 4 | 96.8% | 98.2% | 95.6% |
| `src/pystachy_compiler/ircheck.py` | 1065 | 32 | 97.0% | 798 | 33 | 95.9% | 96.5% | 86.4% |
| `src/pystachy_compiler/lexer.py` | 661 | 29 | 95.6% | 364 | 27 | 92.6% | 94.5% | 94.5% |
| `src/pystachy_compiler/llvm_abi.py` | 12 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/llvm_state.py` | 23 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/loader.py` | 5134 | 262 | 94.9% | 3238 | 288 | 91.1% | 93.4% | 93.3% |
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
| `src/pystachy_compiler/statements.py` | 2073 | 75 | 96.4% | 1140 | 81 | 92.9% | 95.1% | 95.1% |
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
| `src/pystachy_compiler/variables.py` | 2223 | 120 | 94.6% | 1382 | 137 | 90.1% | 92.9% | 92.8% |
