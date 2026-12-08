## Native runtime coverage

Commit `304452bd47f7804e915d8231eb430873eb6ba065`: lines **91.6%** (4918 of 5370) and branches **76.5%** (4415 of 5774) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 93.0%, regions 86.8%. `pys_init` ran 7310 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (6 shards) | 9896 passed, 0 failed | 3380 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 149 passed, 0 failed | 138 s |

### Changed since 61e48f74b44100a375f18647be9f078d699dadcf (merge base `61e48f74b441`)

Changed lines of code: 10 of 11 run (90.9%); their branches: 6 of 6 taken (100.0%).

| File | Lines not run | Branches not taken |
|---|---|---|
| `runtime.c` | 2799 | - |

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 4049 | 323 | 92.0% | 4712 | 1165 | 75.3% | 93.8% | 85.6% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 5370 | 452 | **91.6%** | 5774 | 1359 | **76.5%** | 93.0% | 86.8% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 174 | 86 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 462 | 448 | 94.4% | 382 | 81.7% | 48 | 97.9% |
| strings | 1076 | 190 | 96.8% | 290 | 91.4% | 34 | 94.1% |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1469 | 401 | 97.3% | 296 | 87.8% | 70 | 98.6% |
| generic repr / equality / ordering driven by a type descriptor | 2153 | 108 | 97.2% | 112 | 74.1% | 33 | 93.9% |
| lists | 2409 | 116 | 98.3% | 76 | 90.8% | 36 | 94.4% |
| dicts: CPython's compact ordered layout | 2688 | 46 | 93.5% | 40 | 77.5% | 16 | 81.2% |
| sets: CPython's setobject.c | 2834 | 1 | 100.0% | 0 | - | 0 | - |
| dynamic values | 2868 | 199 | 95.0% | 244 | 83.6% | 60 | 98.3% |
| formatting: f"{x:spec}" | 3238 | 60 | 100.0% | 152 | 92.1% | 4 | 100.0% |
| I/O and process | 3311 | 734 | 93.1% | 1016 | 78.0% | 96 | 92.7% |
| child processes (lib/subprocess.py) | 4226 | 467 | 71.1% | 542 | 47.4% | 53 | 77.4% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 4852 | 667 | 94.8% | 842 | 74.0% | 84 | 98.8% |
| the time module: clocks and sleep | 5782 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 5842 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 5922 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 6198 | 302 | 93.0% | 406 | 67.5% | 35 | 97.1% |
| tables | 6541 | 122 | 95.9% | 124 | 79.0% | 24 | 91.7% |
