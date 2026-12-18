## Native runtime coverage

Commit `ed46e3f8d9e22c5d401640e84db070647ed7256f`: lines **90.4%** (4884 of 5405) and branches **76.0%** (4348 of 5722) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 92.0%, regions 86.1%. `pys_init` ran 8291 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (6 shards) | 11077 passed, 0 failed | 3601 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 150 passed, 0 failed | 185 s |

### Changed since 610280146e97e137899d382802548dbed880f142 (merge base `610280146e97`)

Changed lines of code: 0 of 0 run (-); their branches: 0 of 0 taken (-).

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 4084 | 392 | 90.4% | 4660 | 1180 | 74.7% | 92.7% | 84.7% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 5405 | 521 | **90.4%** | 5722 | 1374 | **76.0%** | 92.0% | 86.1% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 176 | 85 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 461 | 448 | 94.4% | 382 | 81.7% | 48 | 97.9% |
| strings | 1075 | 150 | 94.0% | 220 | 89.5% | 24 | 95.8% |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1416 | 400 | 97.0% | 290 | 87.9% | 69 | 97.1% |
| generic repr / equality / ordering driven by a type descriptor | 2100 | 107 | 97.2% | 106 | 75.5% | 32 | 93.8% |
| lists | 2355 | 28 | 82.1% | 18 | 72.2% | 12 | 83.3% |
| dicts: CPython's compact ordered layout | 2527 | 31 | 90.3% | 18 | 66.7% | 14 | 78.6% |
| dynamic values | 2685 | 160 | 93.8% | 194 | 83.5% | 57 | 98.2% |
| formatting: f"{x:spec}" | 3013 | 60 | 100.0% | 152 | 92.1% | 4 | 100.0% |
| I/O and process | 3086 | 836 | 93.8% | 1126 | 79.5% | 100 | 94.0% |
| child processes (lib/subprocess.py) | 4128 | 467 | 71.1% | 542 | 47.4% | 53 | 77.4% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 4754 | 785 | 87.8% | 892 | 72.4% | 100 | 93.0% |
| the time module: clocks and sleep | 5851 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 5911 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 5991 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 6267 | 302 | 93.0% | 406 | 67.5% | 35 | 97.1% |
| tables | 6610 | 122 | 95.9% | 124 | 79.0% | 24 | 91.7% |
