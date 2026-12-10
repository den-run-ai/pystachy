## Native runtime coverage

Commit `48bb1b267f80ad00adce5c17cab8f38f52b470fc`: lines **90.9%** (4903 of 5395) and branches **75.9%** (4368 of 5752) of `runtime.c` (with the `ryu/` and `mpz/` files it includes), `pyembed.c` and `pyext.c`, as clang's source-based coverage counts them; functions 92.5%, regions 86.2%. `pys_init` ran 7564 times: the program runs whose profiles were written.
Programs built by the native compiler against an instrumented runtime; `runtime.py`, compiled by Pystachy, is not measured, nor are the C probes. The compiler's own coverage is the [hosted compiler coverage](https://github.com/den-run-ai/pystachy/blob/badges/coverage.md).

| Suite | Runs | Checks | Time |
|---|---|---|---:|
| corpus | `tests/run.sh`, JIT and AOT (6 shards) | 10169 passed, 0 failed | 2793 s |
| ffi | `tests/ffi/run.sh`, AOT and extension modules | 149 passed, 0 failed | 128 s |

### Changed since 858926c6c (merge base `858926c6cfc0`)

Changed lines of code: 74 of 74 run (100.0%); their branches: 79 of 88 taken (89.8%).

| File | Lines not run | Branches not taken |
|---|---|---|
| `runtime.c` | - | 3829 (1 of 4), 3833 (1 of 8), 3837 (3 of 6), 3853 (1 of 2), 3868 (1 of 2), 3872 (1 of 4), 3885 (1 of 2) |

| File | Lines | Missed | Lines % | Branches | Missed | Branches % | Functions % | Regions % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpz/mpz.c` | 364 | 2 | 99.5% | 390 | 10 | 97.4% | 100.0% | 99.1% |
| `pyembed.c` | 357 | 17 | 95.2% | 400 | 135 | 66.2% | 96.9% | 84.9% |
| `pyext.c` | 128 | 10 | 92.2% | 142 | 41 | 71.1% | 100.0% | 83.9% |
| `runtime.c` | 4074 | 363 | 91.1% | 4690 | 1190 | 74.6% | 93.3% | 84.9% |
| `ryu/common.h` | 66 | 46 | 30.3% | 6 | 6 | 0.0% | 44.4% | 23.5% |
| `ryu/d2s.c` | 284 | 13 | 95.4% | 118 | 2 | 98.3% | 71.4% | 98.3% |
| `ryu/d2s_intrinsics.h` | 84 | 41 | 51.2% | 2 | 0 | 100.0% | 69.2% | 76.5% |
| `ryu/d2s_small_table.h` | 38 | 0 | 100.0% | 4 | 0 | 100.0% | 100.0% | 100.0% |
| **Total** | 5395 | 492 | **90.9%** | 5752 | 1384 | **75.9%** | 92.5% | 86.2% |

`runtime.c` by section (the comments that start them):

| Section | From line | Lines | Lines % | Branches | Branches % | Functions | Functions % |
|---|---:|---:|---:|---:|---:|---:|---:|
| (declarations) | 1 | 9 | 55.6% | 2 | 50.0% | 2 | 50.0% |
| memory: conservative mark-and-sweep garbage collector | 175 | 86 | 100.0% | 72 | 93.1% | 8 | 100.0% |
| the page heap | 463 | 448 | 94.4% | 382 | 81.7% | 48 | 97.9% |
| strings | 1077 | 157 | 94.3% | 228 | 89.5% | 28 | 96.4% |
| promoting ints (# pystachy: python-int, docs/python-int.md) | 1430 | 400 | 97.2% | 296 | 87.8% | 69 | 98.6% |
| generic repr / equality / ordering driven by a type descriptor | 2113 | 108 | 97.2% | 112 | 74.1% | 33 | 93.9% |
| lists | 2369 | 116 | 95.7% | 76 | 82.9% | 36 | 94.4% |
| dicts: CPython's compact ordered layout | 2648 | 46 | 93.5% | 40 | 80.0% | 16 | 81.2% |
| dynamic values | 2827 | 160 | 93.8% | 194 | 83.0% | 57 | 98.2% |
| formatting: f"{x:spec}" | 3155 | 60 | 100.0% | 152 | 92.1% | 4 | 100.0% |
| I/O and process | 3228 | 791 | 93.6% | 1088 | 78.3% | 100 | 93.0% |
| child processes (lib/subprocess.py) | 4225 | 467 | 71.1% | 542 | 47.4% | 53 | 77.4% |
| exceptions: table-driven unwinding (the Itanium C++ ABI's) | 4851 | 708 | 90.3% | 860 | 72.7% | 91 | 94.5% |
| the time module: clocks and sleep | 5848 | 51 | 98.0% | 50 | 48.0% | 11 | 90.9% |
| select: a POSIX integer-descriptor subset | 5908 | 73 | 87.7% | 62 | 71.0% | 2 | 100.0% |
| the errno module: the platform's error numbers | 5988 | 4 | 50.0% | 4 | 75.0% | 1 | 100.0% |
| temporary directories: tempfile.mkdtemp, os.remove, os.rmdir | 6264 | 302 | 93.0% | 406 | 67.5% | 35 | 97.1% |
| tables | 6607 | 122 | 95.9% | 124 | 79.0% | 24 | 91.7% |
