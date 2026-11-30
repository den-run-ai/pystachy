## Native runtime coverage

Commit `62afc2e0f8aab1a7ce53ae94df880ba3043d3705`: lines **94.5%** (8335 of 8816) and branches **83.4%** (8818 of 10578) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 96.0%, regions 90.8%. `pys_init` ran 7092 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (6 shards) | 9652 passed, 0 failed | 3030 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 149 passed, 0 failed | 134 s |

### Changed since 4799a9bc5 (merge base `4799a9bc5865`)

Changed lines of code: 93 of 94 run (98.9%); their branches: 104 of 114 taken (91.2%).

| File | Lines not run | Branches not taken |
|---|---|---|
| `runtime.c` | 5711 | 5696 (1 of 12), 5800 (1 of 2), 5817 (1 of 6), 5824 (1 of 4), 8872 (1 of 2), 8873 (1 of 2), 8876 (1 of 2), 8877 (1 of 2), 8878 (1 of 2), 8886 (1 of 4) |

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 7495 | 352 | 95.3% | 9516 | 1566 | 83.5% | 96.8% | 90.7% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 8816 | 481 | **94.5%** | 10578 | 1760 | **83.4%** | 96.0% | 90.8% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 174 | 85 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 446 | 443 | 94.4% | 380 | 81.6% | 46 | 97.8% |
| strings | 1051 | 479 | 98.7% | 610 | 93.9% | 73 | 97.3% |
| arithmetic with Python semantics | 1696 | 17 | 100.0% | 22 | 90.9% | 3 | 100.0% |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1727 | 673 | 98.5% | 678 | 92.0% | 104 | 100.0% |
| generic repr / equality / ordering driven by a type descriptor | 2695 | 605 | 97.9% | 1086 | 87.4% | 67 | 97.0% |
| lists | 3457 | 803 | 99.1% | 1058 | 86.1% | 100 | 98.0% |
| dicts: CPython's compact ordered layout | 4427 | 502 | 99.8% | 636 | 92.6% | 106 | 100.0% |
| sets: CPython's setobject.c | 5121 | 82 | 100.0% | 106 | 95.3% | 13 | 100.0% |
| dynamic values | 5245 | 1315 | 97.6% | 1762 | 90.8% | 185 | 99.5% |
| formatting: f"{x:spec}" | 6839 | 66 | 100.0% | 158 | 87.3% | 5 | 100.0% |
| I/O and process | 6918 | 773 | 93.4% | 1038 | 78.4% | 98 | 92.9% |
| child processes (lib/subprocess.py) | 7875 | 469 | 71.2% | 542 | 47.4% | 53 | 77.4% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 8499 | 667 | 94.8% | 842 | 74.2% | 84 | 98.8% |
| the time module: clocks and sleep | 9429 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 9489 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 9569 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 9845 | 302 | 93.0% | 406 | 67.5% | 35 | 97.1% |
| tables | 10188 | 118 | 99.2% | 114 | 86.0% | 23 | 95.7% |
