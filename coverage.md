## Hosted compiler coverage

Commit `cb51df54dad748de1d631d2fb880ae9123066d62`: statements **94.1%** (76400 of 81155) and branches **89.9%** (39749 of 44198); 92.7% together, coverage.py's total. 5 suites, 12682 processes measured.
The statements and branches of `src/pystachy_compiler/`, run by CPython; not `runtime.c`, `runtime.py`, `lib/` or the compiled programs, which run as native code ([native runtime coverage](https://github.com/den-run-ai/pystachy/blob/badges/runtime-coverage.md)).

| Suite | Runs | Checks | Processes | Time | Statements | Branches |
|---|---|---|---:|---:|---:|---:|
| corpus | `tests/run.sh`, JIT and AOT (16 shards) | 12299 passed, 0 failed | 12315 | 9446 s | 91.9% | 87.3% |
| ffi | `tests/ffi/run.sh`, JIT and AOT | 200 passed, 0 failed; skipped: py_coerce (the CPython-hosted compiler's own locale coercion reaches the program) | 180 | 206 s | 42.8% | 35.2% |
| cache | `tests/cache.sh` | 99 passed, 0 failed | 53 | 678 s | 32.1% | 23.5% |
| unit | `tools/test_typed*.py`, `tools/test_function_summaries.py`, the native program cache's, `--emit-ir`'s, the C runtime cache's, `ctypes_schema.py`'s and `source_lines.py`'s | 803 tests, OK | 9 | 198 s | 47.6% | 40.9% |
| ir | `tools/check_ir.sh`: `pystachy.py`, `runtime.py`, `bench/`, the `tests/ir/` contracts | the IR check and llvm-as accept the IR of 125 programs | 125 | 390 s | 55.0% | 48.6% |
| **all** | | | **12682** | | **94.1%** | **89.9%** |

The other suites run 1783 statements and 1162 branches that the corpus does not.

### Changed since 460ba50f80d9290f3b1d89248ac190bac8f73a24 (merge base `460ba50f80d9`)

Changed statements: 2013 of 2139 run (94.1%); their branches: 1129 of 1268 taken (89.0%).

| File | Statements not run | Branches not taken |
|---|---|---|
| `src/pystachy_compiler/analysis.py` | 2864, 2883, 2890, 2892, 2899, 2902, 2921, 2932-2934, 2998 | 2863->2864, 2882->2883, 2889->2890, 2891->2892, 2898->2899, 2901->2902, 2920->2921, 2931->2932, 2932->2933, 2932->2935, 2933->2932, 2933->2934, 2997->2998 |
| `src/pystachy_compiler/bigints.py` | - | 173->175 |
| `src/pystachy_compiler/builtin_bases.py` | 625, 744, 792 | 529->531, 532->534, 624->625, 639->642, 743->744, 791->792 |
| `src/pystachy_compiler/builtins.py` | 220, 472, 481, 485, 492, 494, 507, 509, 512 | 219->220, 471->472, 480->481, 484->485, 491->492, 493->494, 506->507, 508->509, 511->512 |
| `src/pystachy_compiler/calls.py` | 665, 671, 691, 737, 758, 783, 789, 810, 829, 831, 838, 851, 890-891, 895, 902, 919, 923, 925, 938, 940, 942, 946, 963, 965, 975, 1007, 1020, 1047, 1086, 1101, 1105, 1155 | 153->155, 350->351, 664->665, 670->671, 678->688, 684->688, 690->691, 757->758, 782->783, 788->789, 809->810, 815->818, 828->829, 830->831, 836->838, 850->851, 875->878, 882->885, 889->890, 894->895, 900->902, 918->919, 922->923, 924->925, 937->938, 939->940, 941->942, 945->946, 961->963, 964->965, 974->975, 1006->1007, 1019->1020, 1045->1047, 1085->1086, 1100->1101, 1104->1105, 1154->1155 |
| `src/pystachy_compiler/class_values.py` | - | 675->674 |
| `src/pystachy_compiler/coroutines.py` | 629 | 628->629 |
| `src/pystachy_compiler/declarations.py` | 434, 2775 | 433->434, 2774->2775 |
| `src/pystachy_compiler/driver.py` | 2053-2054, 2056-2057, 2074-2078 | - |
| `src/pystachy_compiler/dynamic.py` | 5029 | 5028->5029 |
| `src/pystachy_compiler/exceptions.py` | 1033, 1048-1050, 1077, 1080, 1153, 1167, 1177 | 1032->1033, 1046->1048, 1076->1077, 1079->1080, 1146->1153, 1166->1167, 1176->1177 |
| `src/pystachy_compiler/functions.py` | - | 484->480 |
| `src/pystachy_compiler/generators.py` | 1549, 1551, 1562, 1567, 1797, 1898, 1914 | 1548->1549, 1550->1551, 1561->1562, 1566->1567, 1796->1797, 1897->1898, 1913->1914 |
| `src/pystachy_compiler/ircheck.py` | 777, 783, 787, 795-796, 798-799, 1493 | 776->777, 782->783, 786->787, 792->794, 794->795, 797->798, 1492->1493 |
| `src/pystachy_compiler/loader.py` | 2624, 2626, 2672, 2678, 2697, 2713, 2768, 3334, 3449, 4319, 5233, 5277 | 2623->2624, 2625->2626, 2671->2672, 2677->2678, 2696->2697, 2712->2713, 2767->2768, 3333->3334, 3448->3449, 3486->3488, 4316->4318, 4318->4319, 5225->5233, 5227->5225, 5229->5225, 5231->5225, 5271->5276, 5276->5277, 6223->6227 |
| `src/pystachy_compiler/lower_module.py` | 650-652 | 648->650, 651->652, 651->653 |
| `src/pystachy_compiler/memory_ir.py` | - | 46->47 |
| `src/pystachy_compiler/program.py` | 2985, 2994, 3033, 3661 | 2984->2985, 2989->2994, 3032->3033, 3660->3661 |
| `src/pystachy_compiler/statements.py` | - | 1938->1941 |
| `src/pystachy_compiler/templates.py` | 2052, 2070, 2073, 2078, 2080, 2083, 2085, 2091 | 2051->2052, 2069->2070, 2072->2073, 2077->2078, 2079->2080, 2082->2083, 2084->2085, 2086->2061, 2090->2091 |
| `src/pystachy_compiler/utils.py` | 820, 822 | 819->820, 821->822 |
| `src/pystachy_compiler/variables.py` | 1186, 1188, 1198, 2119 | 1185->1186, 1187->1188, 1195->1198, 1229->1233, 2107->2106, 2118->2119 |

| Module | Statements | Missed | Statements % | Branches | Missed | Branches % | Total | Corpus alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `src/pystachy_compiler/analysis.py` | 2451 | 106 | 95.7% | 1988 | 124 | 93.8% | 94.8% | 94.8% |
| `src/pystachy_compiler/aot_runtime.py` | 132 | 14 | 89.4% | 66 | 13 | 80.3% | 86.4% | 86.4% |
| `src/pystachy_compiler/argparse_schema.py` | 332 | 25 | 92.5% | 210 | 27 | 87.1% | 90.4% | 90.4% |
| `src/pystachy_compiler/bigints.py` | 1083 | 37 | 96.6% | 444 | 42 | 90.5% | 94.8% | 94.8% |
| `src/pystachy_compiler/builtin_bases.py` | 569 | 35 | 93.8% | 292 | 35 | 88.0% | 91.9% | 91.9% |
| `src/pystachy_compiler/builtins.py` | 3950 | 192 | 95.1% | 2356 | 196 | 91.7% | 93.8% | 93.1% |
| `src/pystachy_compiler/cache_toolchain.py` | 245 | 23 | 90.6% | 132 | 18 | 86.4% | 89.1% | 6.1% |
| `src/pystachy_compiler/cached_run.py` | 235 | 59 | 74.9% | 116 | 35 | 69.8% | 73.2% | 14.5% |
| `src/pystachy_compiler/callbacks.py` | 184 | 2 | 98.9% | 92 | 3 | 96.7% | 98.2% | 96.7% |
| `src/pystachy_compiler/calls.py` | 2523 | 120 | 95.2% | 1450 | 124 | 91.4% | 93.9% | 92.8% |
| `src/pystachy_compiler/class_proof.py` | 515 | 34 | 93.4% | 354 | 33 | 90.7% | 92.3% | 91.6% |
| `src/pystachy_compiler/class_values.py` | 691 | 24 | 96.5% | 342 | 28 | 91.8% | 95.0% | 95.0% |
| `src/pystachy_compiler/containers.py` | 1361 | 44 | 96.8% | 730 | 45 | 93.8% | 95.7% | 95.7% |
| `src/pystachy_compiler/conversions.py` | 432 | 14 | 96.8% | 274 | 13 | 95.3% | 96.2% | 96.2% |
| `src/pystachy_compiler/coroutines.py` | 483 | 31 | 93.6% | 220 | 29 | 86.8% | 91.5% | 91.5% |
| `src/pystachy_compiler/ctypes_schema.py` | 221 | 2 | 99.1% | 122 | 2 | 98.4% | 98.8% | 37.3% |
| `src/pystachy_compiler/dataflow.py` | 289 | 0 | 100.0% | 196 | 3 | 98.5% | 99.4% | 70.5% |
| `src/pystachy_compiler/declarations.py` | 4086 | 215 | 94.7% | 2738 | 227 | 91.7% | 93.5% | 92.9% |
| `src/pystachy_compiler/diagnostics.py` | 340 | 109 | 67.9% | 128 | 69 | 46.1% | 62.0% | 60.5% |
| `src/pystachy_compiler/driver.py` | 2706 | 1425 | 47.3% | 1456 | 1051 | 27.8% | 40.5% | 34.4% |
| `src/pystachy_compiler/dynamic.py` | 6596 | 305 | 95.4% | 3086 | 329 | 89.3% | 93.5% | 93.5% |
| `src/pystachy_compiler/dynamic_proof.py` | 416 | 7 | 98.3% | 260 | 8 | 96.9% | 97.8% | 90.5% |
| `src/pystachy_compiler/emission.py` | 1348 | 42 | 96.9% | 740 | 59 | 92.0% | 95.2% | 94.0% |
| `src/pystachy_compiler/exceptions.py` | 1676 | 60 | 96.4% | 822 | 53 | 93.6% | 95.5% | 95.5% |
| `src/pystachy_compiler/expressions.py` | 6282 | 175 | 97.2% | 3610 | 180 | 95.0% | 96.4% | 96.4% |
| `src/pystachy_compiler/flow.py` | 861 | 4 | 99.5% | 606 | 8 | 98.7% | 99.2% | 98.6% |
| `src/pystachy_compiler/frames.py` | 162 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/functions.py` | 546 | 9 | 98.4% | 284 | 13 | 95.4% | 97.3% | 86.4% |
| `src/pystachy_compiler/gen.py` | 3782 | 2 | 99.9% | 6 | 0 | 100.0% | 99.9% | 99.8% |
| `src/pystachy_compiler/generators.py` | 1383 | 51 | 96.3% | 628 | 55 | 91.2% | 94.7% | 94.7% |
| `src/pystachy_compiler/interfaces.py` | 1073 | 57 | 94.7% | 554 | 64 | 88.4% | 92.6% | 92.6% |
| `src/pystachy_compiler/ir.py` | 409 | 7 | 98.3% | 194 | 7 | 96.4% | 97.7% | 95.4% |
| `src/pystachy_compiler/ir_module.py` | 131 | 1 | 99.2% | 2 | 1 | 50.0% | 98.5% | 97.0% |
| `src/pystachy_compiler/ircheck.py` | 1164 | 43 | 96.3% | 866 | 40 | 95.4% | 95.9% | 85.3% |
| `src/pystachy_compiler/lexer.py` | 681 | 31 | 95.4% | 374 | 30 | 92.0% | 94.2% | 94.2% |
| `src/pystachy_compiler/llvm_abi.py` | 12 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/llvm_state.py` | 25 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/loader.py` | 5423 | 271 | 95.0% | 3432 | 303 | 91.2% | 93.5% | 93.3% |
| `src/pystachy_compiler/local_versions.py` | 60 | 0 | 100.0% | 40 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/lower_module.py` | 548 | 20 | 96.4% | 300 | 14 | 95.3% | 96.0% | 57.9% |
| `src/pystachy_compiler/lowering.py` | 762 | 5 | 99.3% | 454 | 9 | 98.0% | 98.8% | 98.4% |
| `src/pystachy_compiler/machine_ir.py` | 142 | 5 | 96.5% | 80 | 1 | 98.8% | 97.3% | 89.2% |
| `src/pystachy_compiler/memory_ir.py` | 47 | 5 | 89.4% | 24 | 5 | 79.2% | 85.9% | 69.0% |
| `src/pystachy_compiler/module.py` | 41 | 0 | 100.0% | 0 | 0 | - | 100.0% | 100.0% |
| `src/pystachy_compiler/names.py` | 37 | 0 | 100.0% | 12 | 0 | 100.0% | 100.0% | 100.0% |
| `src/pystachy_compiler/optimizations.py` | 1913 | 45 | 97.6% | 1116 | 52 | 95.3% | 96.8% | 96.1% |
| `src/pystachy_compiler/parser.py` | 2109 | 104 | 95.1% | 1178 | 102 | 91.3% | 93.7% | 93.7% |
| `src/pystachy_compiler/patterns.py` | 467 | 22 | 95.3% | 254 | 21 | 91.7% | 94.0% | 94.0% |
| `src/pystachy_compiler/pipeline.py` | 206 | 13 | 93.7% | 72 | 15 | 79.2% | 89.9% | 80.9% |
| `src/pystachy_compiler/program.py` | 2654 | 110 | 95.9% | 1832 | 129 | 93.0% | 94.7% | 94.6% |
| `src/pystachy_compiler/program_cache.py` | 584 | 69 | 88.2% | 240 | 29 | 87.9% | 88.1% | 11.8% |
| `src/pystachy_compiler/reflection.py` | 3077 | 179 | 94.2% | 1580 | 171 | 89.2% | 92.5% | 92.4% |
| `src/pystachy_compiler/scalar_ir.py` | 47 | 4 | 91.5% | 22 | 4 | 81.8% | 88.4% | 73.9% |
| `src/pystachy_compiler/scope.py` | 534 | 4 | 99.3% | 294 | 7 | 97.6% | 98.7% | 98.7% |
| `src/pystachy_compiler/source_lines.py` | 132 | 1 | 99.2% | 58 | 2 | 96.6% | 98.4% | 90.5% |
| `src/pystachy_compiler/specs.py` | 435 | 3 | 99.3% | 140 | 3 | 97.9% | 99.0% | 99.0% |
| `src/pystachy_compiler/statements.py` | 2315 | 79 | 96.6% | 1286 | 90 | 93.0% | 95.3% | 95.2% |
| `src/pystachy_compiler/structs.py` | 225 | 27 | 88.0% | 128 | 23 | 82.0% | 85.8% | 85.8% |
| `src/pystachy_compiler/structure.py` | 142 | 0 | 100.0% | 82 | 2 | 97.6% | 99.1% | 98.2% |
| `src/pystachy_compiler/symbols.py` | 261 | 3 | 98.9% | 36 | 3 | 91.7% | 98.0% | 98.0% |
| `src/pystachy_compiler/syntax.py` | 239 | 6 | 97.5% | 138 | 7 | 94.9% | 96.6% | 95.0% |
| `src/pystachy_compiler/templates.py` | 1611 | 81 | 95.0% | 992 | 97 | 90.2% | 93.2% | 93.2% |
| `src/pystachy_compiler/union_arithmetic.py` | 413 | 19 | 95.4% | 224 | 17 | 92.4% | 94.3% | 94.3% |
| `src/pystachy_compiler/union_proof.py` | 1295 | 26 | 98.0% | 972 | 39 | 96.0% | 97.1% | 93.1% |
| `src/pystachy_compiler/union_state.py` | 786 | 6 | 99.2% | 458 | 11 | 97.6% | 98.6% | 97.7% |
| `src/pystachy_compiler/unions.py` | 1118 | 40 | 96.4% | 572 | 45 | 92.1% | 95.0% | 95.0% |
| `src/pystachy_compiler/utils.py` | 1119 | 69 | 93.8% | 614 | 52 | 91.5% | 93.0% | 89.7% |
| `src/pystachy_compiler/variables.py` | 3038 | 234 | 92.3% | 1826 | 232 | 87.3% | 90.4% | 90.4% |
