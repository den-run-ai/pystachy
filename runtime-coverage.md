## Native runtime coverage

Commit `26e7f9c641ef03dc49f2fb4795499c7d0438d3e6`: lines **91.0%** (4925 of 5411) and branches **76.3%** (4417 of 5792) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 92.5%, regions 86.6%. `pys_init` ran 7362 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (6 shards) | 9949 passed, 0 failed | 2671 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 149 passed, 0 failed | 129 s |

### Changed since 304452bd47f7804e915d8231eb430873eb6ba065 (merge base `304452bd47f7`)

Changed lines of code: 8 of 42 run (19.0%); their branches: 2 of 18 taken (11.1%).

| File | Lines not run | Branches not taken |
|---|---|---|
| `runtime.c` | 5688-5691, 5693-5710, 5715-5726 | 5696 (2 of 2), 5698 (6 of 6), 5707 (2 of 2), 5708 (2 of 2), 5709 (2 of 2), 5713 (2 of 4) |

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 4090 | 357 | 91.3% | 4730 | 1181 | 75.0% | 93.2% | 85.3% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 5411 | 486 | **91.0%** | 5792 | 1375 | **76.3%** | 92.5% | 86.6% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 175 | 86 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 463 | 448 | 94.4% | 382 | 81.7% | 48 | 97.9% |
| strings | 1077 | 190 | 96.8% | 290 | 91.4% | 34 | 94.1% |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1470 | 401 | 97.3% | 296 | 87.8% | 70 | 98.6% |
| generic repr / equality / ordering driven by a type descriptor | 2154 | 108 | 97.2% | 112 | 74.1% | 33 | 93.9% |
| lists | 2410 | 116 | 98.3% | 76 | 90.8% | 36 | 94.4% |
| dicts: CPython's compact ordered layout | 2689 | 46 | 93.5% | 40 | 77.5% | 16 | 81.2% |
| sets: CPython's setobject.c | 2835 | 1 | 100.0% | 0 | - | 0 | - |
| dynamic values | 2869 | 199 | 95.0% | 244 | 83.6% | 60 | 98.3% |
| formatting: f"{x:spec}" | 3239 | 60 | 100.0% | 152 | 92.1% | 4 | 100.0% |
| I/O and process | 3312 | 734 | 93.1% | 1016 | 78.0% | 96 | 92.7% |
| child processes (lib/subprocess.py) | 4227 | 467 | 71.1% | 542 | 47.4% | 53 | 77.4% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 4853 | 708 | 90.3% | 860 | 72.7% | 91 | 94.5% |
| the time module: clocks and sleep | 5850 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 5910 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 5990 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 6266 | 302 | 93.0% | 406 | 67.5% | 35 | 97.1% |
| tables | 6609 | 122 | 95.9% | 124 | 79.0% | 24 | 91.7% |
