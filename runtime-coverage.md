## Native runtime coverage

Commit `5ba8ab86ce53bbab392aea787b71c44297c012f7`: lines **92.5%** (5815 of 6287) and branches **79.2%** (5506 of 6956) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 93.8%, regions 88.4%. `pys_init` ran 7214 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (6 shards) | 9797 passed, 0 failed | 2437 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 149 passed, 0 failed | 132 s |

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 4966 | 343 | 93.1% | 5894 | 1256 | 78.7% | 94.6% | 87.8% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 6287 | 472 | **92.5%** | 6956 | 1450 | **79.2%** | 93.8% | 88.4% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 174 | 85 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 446 | 448 | 94.4% | 382 | 81.4% | 48 | 97.9% |
| strings | 1057 | 190 | 96.8% | 290 | 91.4% | 34 | 94.1% |
| arithmetic with Python semantics | 1437 | 1 | 100.0% | 0 | - | 0 | - |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1451 | 639 | 98.0% | 642 | 90.8% | 91 | 98.9% |
| generic repr / equality / ordering driven by a type descriptor | 2391 | 111 | 97.3% | 118 | 71.2% | 34 | 94.1% |
| lists | 2645 | 171 | 97.1% | 138 | 89.1% | 43 | 95.3% |
| dicts: CPython's compact ordered layout | 2984 | 50 | 92.0% | 40 | 77.5% | 20 | 80.0% |
| sets: CPython's setobject.c | 3138 | 1 | 100.0% | 0 | - | 0 | - |
| dynamic values | 3172 | 773 | 96.8% | 994 | 89.6% | 116 | 99.1% |
| formatting: f"{x:spec}" | 4172 | 66 | 95.5% | 158 | 90.5% | 5 | 100.0% |
| I/O and process | 4251 | 773 | 93.4% | 1038 | 78.4% | 98 | 92.9% |
| child processes (lib/subprocess.py) | 5208 | 469 | 71.2% | 542 | 47.4% | 53 | 77.4% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 5832 | 667 | 94.8% | 842 | 74.2% | 84 | 98.8% |
| the time module: clocks and sleep | 6762 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 6822 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 6902 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 7178 | 302 | 93.0% | 406 | 67.5% | 35 | 97.1% |
| tables | 7521 | 118 | 99.2% | 114 | 86.0% | 23 | 95.7% |
