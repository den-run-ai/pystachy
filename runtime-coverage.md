## Native runtime coverage

Commit `48a12949f5e57fe02758430f03d3285eabc247f2`: lines **93.3%** (6765 of 7251) and branches **80.8%** (6601 of 8172) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 93.9%, regions 89.0%. `pys_init` ran 7100 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (6 shards) | 9669 passed, 0 failed | 2895 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 149 passed, 0 failed | 179 s |

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 5930 | 357 | 94.0% | 7110 | 1377 | 80.6% | 94.7% | 88.6% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 7251 | 486 | **93.3%** | 8172 | 1571 | **80.8%** | 93.9% | 89.0% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 174 | 85 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 446 | 444 | 94.4% | 380 | 81.6% | 47 | 97.9% |
| strings | 1052 | 449 | 98.7% | 576 | 93.6% | 68 | 97.1% |
| arithmetic with Python semantics | 1671 | 1 | 100.0% | 0 | - | 0 | - |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1685 | 639 | 98.0% | 642 | 90.8% | 91 | 98.9% |
| generic repr / equality / ordering driven by a type descriptor | 2625 | 214 | 95.3% | 208 | 68.3% | 53 | 92.5% |
| lists | 2988 | 527 | 98.3% | 700 | 86.4% | 67 | 94.0% |
| dicts: CPython's compact ordered layout | 3707 | 51 | 92.2% | 40 | 77.5% | 20 | 80.0% |
| sets: CPython's setobject.c | 3863 | 6 | 100.0% | 0 | - | 5 | 100.0% |
| dynamic values | 3902 | 1022 | 97.0% | 1386 | 89.8% | 125 | 99.2% |
| formatting: f"{x:spec}" | 5169 | 66 | 100.0% | 158 | 91.1% | 5 | 100.0% |
| I/O and process | 5248 | 773 | 93.4% | 1038 | 78.4% | 98 | 92.9% |
| child processes (lib/subprocess.py) | 6205 | 469 | 71.2% | 542 | 47.4% | 53 | 77.4% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 6829 | 667 | 94.8% | 842 | 74.2% | 84 | 98.8% |
| the time module: clocks and sleep | 7759 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 7819 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 7899 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 8175 | 302 | 93.0% | 406 | 67.5% | 35 | 97.1% |
| tables | 8518 | 118 | 99.2% | 114 | 86.0% | 23 | 95.7% |
