## Native runtime coverage

Commit `5f2e23ad51b484c6547c718ad3979c165e429919`: lines **91.8%** (5175 of 5635) and branches **76.9%** (4647 of 6042) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 93.1%, regions 87.2%. `pys_init` ran 7230 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (6 shards) | 9814 passed, 0 failed | 2646 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 149 passed, 0 failed | 126 s |

### Changed since 4799a9bc58657d1040b19718d04753620a4d6f73 (merge base `4799a9bc5865`)

Changed lines of code: 178 of 190 run (93.7%); their branches: 149 of 202 taken (73.8%).

| File | Lines not run | Branches not taken |
|---|---|---|
| `runtime.c` | 2357-2358, 2434, 2515, 2802-2803, 2808, 2867, 8174-8177 | 798 (1 of 6), 821 (1 of 4), 1058 (1 of 2), 2371 (2 of 6), 2856 (3 of 4), 2862 (3 of 4), 3060 (2 of 12), 3116 (1 of 2), 3118 (1 of 2), 3148 (4 of 12), 3422 (1 of 2), 3423 (1 of 6), 3464 (1 of 2), 4035 (1 of 8), 4040 (4 of 8), 4057 (1 of 4), 4305 (2 of 8), 4310 (4 of 8), 4322 (2 of 4), 5516 (1 of 2), 5517 (1 of 2), 5520 (1 of 2), 5521 (1 of 2), 5522 (1 of 2), 5530 (1 of 4), 8150 (1 of 4), 8175 (10 of 10) |

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 4314 | 331 | 92.3% | 4980 | 1201 | 75.9% | 93.9% | 86.1% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 5635 | 460 | **91.8%** | 6042 | 1395 | **76.9%** | 93.1% | 87.2% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 174 | 86 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 462 | 448 | 94.4% | 382 | 81.4% | 48 | 97.9% |
| strings | 1076 | 190 | 96.8% | 290 | 91.4% | 34 | 94.1% |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1470 | 402 | 97.3% | 298 | 87.9% | 71 | 98.6% |
| generic repr / equality / ordering driven by a type descriptor | 2155 | 111 | 97.3% | 118 | 71.2% | 34 | 94.1% |
| lists | 2411 | 171 | 97.1% | 138 | 89.1% | 43 | 95.3% |
| dicts: CPython's compact ordered layout | 2750 | 50 | 92.0% | 40 | 77.5% | 20 | 80.0% |
| sets: CPython's setobject.c | 2904 | 1 | 100.0% | 0 | - | 0 | - |
| dynamic values | 2938 | 356 | 96.9% | 414 | 86.0% | 70 | 98.6% |
| formatting: f"{x:spec}" | 3481 | 66 | 95.5% | 158 | 90.5% | 5 | 100.0% |
| I/O and process | 3560 | 773 | 93.4% | 1038 | 78.3% | 98 | 92.9% |
| child processes (lib/subprocess.py) | 4517 | 467 | 71.1% | 542 | 47.4% | 53 | 77.4% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 5143 | 667 | 94.8% | 842 | 74.0% | 84 | 98.8% |
| the time module: clocks and sleep | 6073 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 6133 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 6213 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 6489 | 302 | 93.0% | 406 | 67.5% | 35 | 97.1% |
| tables | 6832 | 122 | 95.9% | 124 | 79.0% | 24 | 91.7% |
