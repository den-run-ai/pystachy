## Hosted compiler coverage

Commit `460ba50f80d9290f3b1d89248ac190bac8f73a24`: statements **94.1%** (74566 of 79238) and branches **89.9%** (38696 of 43042); 92.6% together, coverage.py's total. 5 suites, 12238 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (16 shards) | 11857 passed, 0 failed | 11873 | 10569 s | 91.9% | 87.2% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 200 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 180 | 208 s | 43.3% | 35.8% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 547 s | 32.4% | 23.9% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 800 tests, OK | 9 | 227 s | 48.1% | 41.4% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 123 programs | 123 | 504 s | 55.5% | 49.1% |
| **all** | | | **12238** | | **94.1%** | **89.9%** |

The other suites run 1777 statements and 1155 branches that the corpus does not.

### Changed since 47db185ced3ab685c46771344b1faa204b188acc (merge base `47db185ced3a`)

Changed statements: 1376 of 1509 run (91.2%); their branches: 777 of 904 taken (86.0%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/analysis.py` | 2360, 2404, 2421, 2427, 2446 | 2359->2360, 2403->2404, 2420->2421, 2426->2427, 2445->2446 |
| `src/pystachy_compiler/coroutines.py` | 52, 57, 101, 123, 132-133, 172-173, 176, 185, 259, 266, 288-291, 319, 322, 335, 348-349, 362, 393, 397, 399, 403, 408, 410, 435-437, 476, 496 | 51->52, 56->57, 100->101, 111->exit, 122->123, 131->132, 170->172, 175->176, 221->235, 258->259, 264->288, 265->266, 288->289, 288->290, 318->319, 321->322, 334->335, 347->348, 361->362, 392->393, 396->397, 398->399, 402->403, 407->408, 409->410, 432->435, 435->436, 435->438, 475->476, 495->496, 511->513, 563->565 |
| `src/pystachy_compiler/declarations.py` | 342, 347, 1904, 2683, 2709, 4708, 4712 | 341->342, 346->347, 1903->1904, 2678->2674, 2682->2683, 2704->2699, 2708->2709, 4256->4257, 4707->4708, 4711->4712 |
| `src/pystachy_compiler/dynamic_proof.py` | 254-255, 270 | 251->254, 254->247, 254->255, 261->260, 269->270 |
| `src/pystachy_compiler/expressions.py` | - | 1396->1397 |
| `src/pystachy_compiler/generators.py` | 404, 417, 530, 535, 537 | 403->404, 415->417, 529->530 |
| `src/pystachy_compiler/loader.py` | 507, 510 | 506->507, 509->510 |
| `src/pystachy_compiler/templates.py` | 1331, 1971, 1979, 2006, 2033, 2036, 2054, 2056, 2059 | 1330->1331, 1970->1971, 1978->1979, 2005->2006, 2032->2033, 2035->2036, 2053->2054, 2055->2056, 2058->2059 |
| `src/pystachy_compiler/utils.py` | 562 | 561->562 |
| `src/pystachy_compiler/variables.py` | 611, 1023, 1039, 1041, 1045, 1059, 1065, 1078, 1081-1086, 1089, 1097, 1118-1120, 1122, 1127-1141, 1146, 1151, 1157, 1638, 1640, 2295, 2316-2317, 2319, 2321-2322, 2329, 2347-2348, 2352, 2389, 2392, 2423, 2426, 2430, 2436, 2458, 2460, 2462, 2469, 2475, 2477, 2530, 2534-2538 | 610->611, 1022->1023, 1038->1039, 1040->1041, 1042->1048, 1044->1045, 1058->1059, 1064->1065, 1077->1078, 1079->1081, 1083->1084, 1083->1085, 1088->1089, 1096->1097, 1117->1118, 1118->1119, 1118->1120, 1121->1122, 1125->1127, 1127->1128, 1127->1141, 1145->1146, 1150->1151, 1153->1157, 1155->1157, 1637->1638, 1639->1640, 2294->2295, 2315->2316, 2316->2291, 2316->2317, 2318->2319, 2320->2321, 2321->2291, 2321->2322, 2328->2329, 2343->2346, 2346->2347, 2351->2352, 2354->2353, 2388->2389, 2391->2392, 2422->2423, 2425->2426, 2429->2430, 2435->2436, 2453->2477, 2457->2458, 2459->2460, 2461->2462, 2468->2469, 2472->2474, 2474->2475, 2529->2530, 2533->2534, 2534->2533, 2534->2535, 2537->2533, 2537->2538 |

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 2349 | 97 | 95.9% | 1904 | 113 | 94.1% | 95.1% | 95.0% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1067 | 37 | 96.5% | 434 | 41 | 90.6% | 94.8% | 94.8% |
| `src/pystachy_compiler/builtin_bases.py` | 470 | 33 | 93.0% | 250 | 31 | 87.6% | 91.1% | 91.1% |
| `src/pystachy_compiler/builtins.py` | 3861 | 183 | 95.3% | 2298 | 187 | 91.9% | 94.0% | 93.3% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 235 | 59 | 74.9% | 116 | 35 | 69.8% | 73.2% | 14.5% |
| `src/pystachy_compiler/callbacks.py` | 184 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 2048 | 84 | 95.9% | 1192 | 84 | 93.0% | 94.8% | 93.5% |
| `src/pystachy_compiler/class_proof.py` | 500 | 34 | 93.2% | 344 | 33 | 90.4% | 92.1% | 91.4% |
| `src/pystachy_compiler/class_values.py` | 683 | 24 | 96.5% | 336 | 27 | 92.0% | 95.0% | 95.0% |
| `src/pystachy_compiler/containers.py` | 1353 | 46 | 96.6% | 724 | 47 | 93.5% | 95.5% | 95.5% |
| `src/pystachy_compiler/conversions.py` | 432 | 14 | 96.8% | 274 | 13 | 95.3% | 96.2% | 96.2% |
| `src/pystachy_compiler/coroutines.py` | 432 | 33 | 92.4% | 200 | 32 | 84.0% | 89.7% | 89.7% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 289 | 0 | 100.0% | 196 | 3 | 98.5% | 99.4% | 70.5% |
| `src/pystachy_compiler/declarations.py` | 4030 | 216 | 94.6% | 2696 | 229 | 91.5% | 93.4% | 92.7% |
| `src/pystachy_compiler/diagnostics.py` | 334 | 109 | 67.4% | 128 | 69 | 46.1% | 61.5% | 60.0% |
| `src/pystachy_compiler/driver.py` | 2678 | 1425 | 46.8% | 1452 | 1051 | 27.6% | 40.0% | 33.9% |
| `src/pystachy_compiler/dynamic.py` | 6592 | 309 | 95.3% | 3084 | 331 | 89.3% | 93.4% | 93.4% |
| `src/pystachy_compiler/dynamic_proof.py` | 409 | 8 | 98.0% | 254 | 9 | 96.5% | 97.4% | 90.6% |
| `src/pystachy_compiler/emission.py` | 1343 | 43 | 96.8% | 736 | 60 | 91.8% | 95.0% | 93.9% |
| `src/pystachy_compiler/exceptions.py` | 1550 | 51 | 96.7% | 754 | 46 | 93.9% | 95.8% | 95.8% |
| `src/pystachy_compiler/expressions.py` | 6265 | 177 | 97.2% | 3596 | 183 | 94.9% | 96.3% | 96.3% |
| `src/pystachy_compiler/flow.py` | 861 | 4 | 99.5% | 606 | 8 | 98.7% | 99.2% | 98.6% |
| `src/pystachy_compiler/frames.py` | 162 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 540 | 9 | 98.3% | 278 | 12 | 95.7% | 97.4% | 86.3% |
| `src/pystachy_compiler/gen.py` | 3743 | 2 | 99.9% | 6 | 0 | 100.0% | 99.9% | 99.8% |
| `src/pystachy_compiler/generators.py` | 1291 | 46 | 96.4% | 574 | 50 | 91.3% | 94.9% | 94.9% |
| `src/pystachy_compiler/interfaces.py` | 1073 | 57 | 94.7% | 554 | 64 | 88.4% | 92.6% | 92.6% |
| `src/pystachy_compiler/ir.py` | 380 | 7 | 98.2% | 164 | 7 | 95.7% | 97.4% | 94.9% |
| `src/pystachy_compiler/ir_module.py` | 129 | 1 | 99.2% | 2 | 1 | 50.0% | 98.5% | 96.9% |
| `src/pystachy_compiler/ircheck.py` | 1103 | 36 | 96.7% | 822 | 34 | 95.9% | 96.4% | 85.9% |
| `src/pystachy_compiler/lexer.py` | 681 | 31 | 95.4% | 374 | 30 | 92.0% | 94.2% | 94.2% |
| `src/pystachy_compiler/llvm_abi.py` | 12 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/llvm_state.py` | 25 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/loader.py` | 5192 | 263 | 94.9% | 3270 | 288 | 91.2% | 93.5% | 93.3% |
| `src/pystachy_compiler/local_versions.py` | 60 | 0 | 100.0% | 40 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/lower_module.py` | 539 | 17 | 96.8% | 292 | 11 | 96.2% | 96.6% | 58.1% |
| `src/pystachy_compiler/lowering.py` | 759 | 5 | 99.3% | 452 | 9 | 98.0% | 98.8% | 98.4% |
| `src/pystachy_compiler/machine_ir.py` | 142 | 5 | 96.5% | 80 | 1 | 98.8% | 97.3% | 89.2% |
| `src/pystachy_compiler/memory_ir.py` | 47 | 5 | 89.4% | 24 | 5 | 79.2% | 85.9% | 69.0% |
| `src/pystachy_compiler/module.py` | 41 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/names.py` | 37 | 0 | 100.0% | 12 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/optimizations.py` | 1913 | 45 | 97.6% | 1116 | 52 | 95.3% | 96.8% | 96.1% |
| `src/pystachy_compiler/parser.py` | 2109 | 104 | 95.1% | 1178 | 102 | 91.3% | 93.7% | 93.7% |
| `src/pystachy_compiler/patterns.py` | 467 | 22 | 95.3% | 254 | 21 | 91.7% | 94.0% | 94.0% |
| `src/pystachy_compiler/pipeline.py` | 206 | 13 | 93.7% | 72 | 15 | 79.2% | 89.9% | 80.9% |
| `src/pystachy_compiler/program.py` | 2572 | 107 | 95.8% | 1770 | 126 | 92.9% | 94.6% | 94.5% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 3077 | 180 | 94.2% | 1580 | 172 | 89.1% | 92.4% | 92.4% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 428 | 3 | 99.3% | 140 | 3 | 97.9% | 98.9% | 98.9% |
| `src/pystachy_compiler/statements.py` | 2299 | 82 | 96.4% | 1272 | 90 | 92.9% | 95.2% | 95.1% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 142 | 0 | 100.0% | 82 | 2 | 97.6% | 99.1% | 98.2% |
| `src/pystachy_compiler/symbols.py` | 256 | 3 | 98.8% | 36 | 3 | 91.7% | 97.9% | 97.9% |
| `src/pystachy_compiler/syntax.py` | 239 | 6 | 97.5% | 138 | 7 | 94.9% | 96.6% | 95.0% |
| `src/pystachy_compiler/templates.py` | 1556 | 73 | 95.3% | 958 | 88 | 90.8% | 93.6% | 93.6% |
| `src/pystachy_compiler/union_arithmetic.py` | 413 | 19 | 95.4% | 224 | 17 | 92.4% | 94.3% | 94.3% |
| `src/pystachy_compiler/union_proof.py` | 1264 | 26 | 97.9% | 942 | 39 | 95.9% | 97.1% | 92.6% |
| `src/pystachy_compiler/union_state.py` | 786 | 6 | 99.2% | 458 | 11 | 97.6% | 98.6% | 97.7% |
| `src/pystachy_compiler/unions.py` | 1116 | 40 | 96.4% | 570 | 45 | 92.1% | 95.0% | 95.0% |
| `src/pystachy_compiler/utils.py` | 1082 | 67 | 93.8% | 594 | 50 | 91.6% | 93.0% | 89.6% |
| `src/pystachy_compiler/variables.py` | 2940 | 235 | 92.0% | 1772 | 231 | 87.0% | 90.1% | 90.0% |
