## Native runtime coverage

Commit `f96efe15f6b92054e4b63cdacc8c44bcfc0a4335`: lines **90.7%** (4815 of 5307) and branches **75.8%** (4300 of 5670) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 92.2%, regions 86.0%. `pys_init` ran 7862 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (6 shards) | 10583 passed, 0 failed | 3656 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 149 passed, 0 failed | 129 s |

### Changed since 6a1ba2fda14df99cca69d9fa34d860131ea3eae0 (merge base `6a1ba2fda14d`)

Changed lines of code: 29 of 29 run (100.0%); their branches: 35 of 36 taken (97.2%).

| File | Lines not run | Branches not taken |
|---|---|---|
| `runtime.c` | - | 3738 (1 of 4) |

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 3986 | 363 | 90.9% | 4608 | 1176 | 74.5% | 93.0% | 84.6% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 5307 | 492 | **90.7%** | 5670 | 1370 | **75.8%** | 92.2% | 86.0% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 175 | 85 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 460 | 448 | 94.4% | 382 | 81.7% | 48 | 97.9% |
| strings | 1074 | 150 | 94.0% | 220 | 89.5% | 24 | 95.8% |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1415 | 400 | 97.0% | 290 | 87.9% | 69 | 97.1% |
| generic repr / equality / ordering driven by a type descriptor | 2099 | 107 | 97.2% | 106 | 74.5% | 32 | 93.8% |
| lists | 2354 | 37 | 86.5% | 28 | 82.1% | 17 | 88.2% |
| dicts: CPython's compact ordered layout | 2532 | 31 | 90.3% | 18 | 66.7% | 14 | 78.6% |
| dynamic values | 2690 | 160 | 93.8% | 194 | 83.0% | 57 | 98.2% |
| formatting: f"{x:spec}" | 3018 | 60 | 100.0% | 152 | 92.1% | 4 | 100.0% |
| I/O and process | 3091 | 805 | 93.7% | 1096 | 78.5% | 99 | 92.9% |
| child processes (lib/subprocess.py) | 4101 | 467 | 71.1% | 542 | 47.4% | 53 | 77.4% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 4727 | 708 | 90.4% | 860 | 72.7% | 91 | 95.6% |
| the time module: clocks and sleep | 5724 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 5784 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 5864 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 6140 | 302 | 93.0% | 406 | 67.5% | 35 | 97.1% |
| tables | 6483 | 122 | 95.9% | 124 | 79.0% | 24 | 91.7% |
