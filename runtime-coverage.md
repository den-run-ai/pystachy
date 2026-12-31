## Native runtime coverage

Commit `cb51df54dad748de1d631d2fb880ae9123066d62`: lines **90.5%** (4985 of 5510) and branches **76.0%** (4463 of 5874) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 92.2%, regions 86.1%. `pys_init` ran 9321 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (6 shards) | 12299 passed, 0 failed | 3694 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 152 passed, 0 failed | 135 s |

### Changed since 460ba50f80d9290f3b1d89248ac190bac8f73a24 (merge base `460ba50f80d9`)

Changed lines of code: 126 of 131 run (96.2%); their branches: 165 of 224 taken (73.7%).

| File | Lines not run | Branches not taken |
|---|---|---|
| `runtime.c` | 2963, 5044-5046, 5051 | 2671 (1 of 4), 2961 (5 of 12), 2963 (1 of 2), 2966 (1 of 4), 3650 (1 of 10), 3653 (1 of 4), 3655 (4 of 10), 3656 (1 of 4), 3983 (1 of 10), 3988 (4 of 10), 3989 (1 of 4), 4945 (2 of 4), 4950 (3 of 6), 4951 (2 of 6), 4960 (1 of 6), 5017 (2 of 6), 5021 (1 of 6), 5027 (1 of 2), 5042 (3 of 6), 5043 (3 of 4), 5044 (6 of 6), 5047 (1 of 4), 5048 (1 of 2), 5049 (5 of 10), 5054 (3 of 6), 6747 (1 of 2), 6749 (1 of 4), 6750 (1 of 4), 6764 (1 of 2) |

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 4189 | 396 | 90.5% | 4812 | 1217 | 74.7% | 92.9% | 84.8% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 5510 | 525 | **90.5%** | 5874 | 1411 | **76.0%** | 92.2% | 86.1% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 176 | 85 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 461 | 448 | 94.4% | 382 | 81.7% | 48 | 97.9% |
| strings | 1093 | 150 | 94.0% | 220 | 89.5% | 24 | 95.8% |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1434 | 400 | 97.0% | 290 | 87.9% | 69 | 97.1% |
| generic repr / equality / ordering driven by a type descriptor | 2120 | 107 | 97.2% | 106 | 75.5% | 32 | 93.8% |
| lists | 2375 | 28 | 82.1% | 18 | 72.2% | 12 | 83.3% |
| dicts: CPython's compact ordered layout | 2547 | 34 | 91.2% | 24 | 70.8% | 14 | 78.6% |
| dynamic values | 2708 | 181 | 94.5% | 222 | 82.9% | 59 | 98.3% |
| formatting: f"{x:spec}" | 3063 | 60 | 100.0% | 152 | 92.1% | 4 | 100.0% |
| I/O and process | 3136 | 846 | 93.9% | 1146 | 79.9% | 106 | 94.3% |
| child processes (lib/subprocess.py) | 4195 | 467 | 71.1% | 542 | 47.4% | 53 | 77.4% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 4821 | 836 | 88.0% | 970 | 71.5% | 108 | 93.5% |
| the time module: clocks and sleep | 5983 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 6043 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 6123 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 6399 | 322 | 93.5% | 426 | 68.8% | 37 | 97.3% |
| tables | 6771 | 122 | 95.9% | 124 | 79.0% | 24 | 91.7% |
