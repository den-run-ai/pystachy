## Native runtime coverage

Commit `3b26099d8fd9f11579e69e3aa97de6f6817beb9f`: lines **90.8%** (5179 of 5703) and branches **76.4%** (4669 of 6108) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 92.4%, regions 86.5%. `pys_init` ran 9554 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (9 shards) | 12638 passed, 0 failed | 4484 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 152 passed, 0 failed | 167 s |

### Changed since 639695b7bc1eef875af4316cbc3f8b1f533ef1e0 (merge base `639695b7bc1e`)

Changed lines of code: 75 of 75 run (100.0%); their branches: 65 of 84 taken (77.4%).

| File | Lines not run | Branches not taken |
|---|---|---|
| `runtime.c` | - | 4096 (7 of 10), 4098 (2 of 4), 4102 (1 of 2), 4112 (1 of 2), 4114 (1 of 4), 4116 (1 of 2), 4122 (4 of 12), 4138 (1 of 2), 4141 (1 of 4) |

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 4382 | 395 | 91.0% | 5046 | 1245 | 75.3% | 93.1% | 85.3% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 5703 | 524 | **90.8%** | 6108 | 1439 | **76.4%** | 92.4% | 86.5% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 176 | 86 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 468 | 448 | 94.4% | 382 | 81.7% | 48 | 97.9% |
| strings | 1096 | 150 | 94.0% | 220 | 89.5% | 24 | 95.8% |
| arithmetic with Python semantics | 1423 | 1 | 100.0% | 0 | - | 0 | - |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1437 | 15 | 73.3% | 22 | 45.5% | 7 | 71.4% |
| int.to_bytes() and int.from_bytes(), as CPython 3.13's int_to_bytes_impl and | 1493 | 481 | 98.3% | 404 | 92.1% | 69 | 100.0% |
| generic repr / equality / ordering driven by a type descriptor | 2230 | 107 | 97.2% | 106 | 75.5% | 32 | 93.8% |
| lists | 2485 | 28 | 82.1% | 18 | 72.2% | 12 | 83.3% |
| dicts: CPython's compact ordered layout | 2657 | 34 | 91.2% | 24 | 70.8% | 14 | 78.6% |
| dynamic values | 2818 | 180 | 94.4% | 222 | 83.3% | 59 | 98.3% |
| formatting: f"{x:spec}" | 3171 | 60 | 100.0% | 152 | 92.1% | 4 | 100.0% |
| I/O and process | 3244 | 920 | 94.3% | 1230 | 79.8% | 113 | 94.7% |
| child processes (lib/subprocess.py) | 4389 | 480 | 71.9% | 552 | 48.2% | 54 | 77.8% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 5035 | 846 | 88.3% | 974 | 71.7% | 110 | 93.6% |
| the time module: clocks and sleep | 6208 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 6268 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 6348 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 6624 | 322 | 93.5% | 426 | 68.8% | 37 | 97.3% |
| tables | 6995 | 122 | 95.9% | 124 | 79.0% | 24 | 91.7% |
