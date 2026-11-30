# Runtime subset benchmarks

These workloads compare the native C helpers with their `runtime.py` replacements
and exercise the compiler's forward-range list-bounds proof. Both versions use
the same workload source, inputs and LLVM toolchain. See [the runtime
guide](../../docs/runtime-in-subset.md) for the ABI and storage contracts, and
[PR #1123](https://github.com/den-run-ai/pystachy/pull/1123) for the migration's
review and validation history.

## Run the paired comparison

Use two clean checkouts with freshly built native `./pystachy` compilers. Build
them separately before timing, and keep other builds and heavy tests off the
host during the measurement. The recorded run uses CPython 3.13.16 and LLVM
18.1.3 on Linux x86-64; its CPU model was not recorded. `PYSTACHY_LLVM` is
mandatory so both builds and runs use the intended matching toolchain.

From the candidate checkout, after building both checkouts:

```sh
export PYSTACHY_LLVM=/path/to/llvm-18/bin
BENCH_BASELINE=../baseline
BENCH_CPU=8  # choose an allowed CPU on this host
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --json /tmp/runtime-subset-result.json
```

Use `--cases scalar range power` to select workloads or `--scale N` to multiply
their iteration counts. The defaults keep the small kernels long enough to
measure without launch time:

| Case | Default iterations | Work measured |
|---|---:|---|
| `scalar` | 120,000,000 | `degrees`, `radians`, and `isclose` with varying operands |
| `range` | 60,000,000 | Positive/negative range lengths and membership |
| `power` | 60,000,000 | Checked integer powers with varying bases and exponents |
| `sum-float` | 5,000 | Compensated float-list sum with a varying float start |
| `sum-int` | 5,000 | Compensated float-list sum with a varying integer start |
| `reduction` | 5,000 | Indexed absolute-value reduction from index one |
| `ascii` | 5,000 | ASCII-only representation and escape processing |
| `unicode` | 5,000 | Mixed-width Unicode representation and escape processing |

List/text construction happens before the measured region. Escape inputs vary
each iteration, and the changing prefix contributes to the checksum. Reduction
inputs are exactly representable so each varying start remains observable.

The controller builds both AOT executables, warms each mode/case, and alternates
before/after order between pairs. Ratios use each program's internal kernel
timer; compilation and process launch are excluded. Wall times are also retained.
Every native output checksum must exactly equal CPython's checksum. This is a
timing guard, not a replacement for the full-output and edge-case regression tests.

Reports start with `complete: false` and become complete only after every
requested case finishes. Failed or interrupted reports must not be presented as
completed comparisons. Source/compiler hashes, toolchain, affinity, checksums,
individual paired samples, build outputs and GC observations are retained.

## Recorded comparison

The [complete report](benchmark.json) compares baseline `f7103067545b43cdcd8ce20dc66b1571425b3a8d`
with the integrated migration and bounds optimization. The final native compiler
was freshly bootstrapped; the report records the measured source identities and
hashes. Later additions of this README and result files do not change those inputs.

| Workload | AOT after / C | JIT after / C |
|---|---:|---:|
| `scalar` | 0.997 | 0.976 |
| `range` | 0.923 | 0.947 |
| `power` | 1.039 | 1.003 |
| `sum-float` | 1.018 | 1.037 |
| `sum-int` | 1.011 | 1.020 |
| `reduction` | 1.008 | 0.239 |
| `ascii` | 0.264 | 0.252 |
| `unicode` | 0.631 | 0.621 |

Ratios are **after / before**; lower is faster. These are medians of seven
alternating pairs pinned to CPU 8 on a shared host. They describe these workloads
and this toolchain, not a universal parity or statistical-significance claim.
Individual samples and their variation are available in the report.

The combined benchmark executable changes from **114,024 to 114,552 bytes** (**+528 bytes; +0.46%**). Numeric/scalar workloads report the same **0.4 MiB** managed-heap peak; float-list reductions report **0.6 MiB** in both versions. The ASCII workload reports **38.0 → 34.4 MiB**, and Unicode **6.1 → 6.0 MiB**.

GC observations come from one separate AOT process per case/version. They cover
the entire program, including input setup, and report managed-heap peaks rounded
to 0.1 MiB. They do not measure RSS, JIT memory or allocation counts. Numeric
helpers preserve their successful-path allocation-free implementations; the ASCII
helper fills one exact-sized string instead of growing an intermediate buffer.

## Independent numeric contract

```sh
python3.13 bench/runtime_subset/numeric_contract.py \
  --before "$BENCH_BASELINE" --after . --compiler ./pystachy \
  --seed 1123 --random-ranges 20000 --json /tmp/runtime-numeric-contract.json
```

The [recorded result](numeric-contract.json) checks 21,352 range lengths,
106,760 memberships and 9,669 integer-power results/errors against the original C
helpers and independent CPython oracles. It exercises signed 64-bit extremes,
unsigned range-count patterns, checked overflow and negative-exponent errors.

The probe extracts the actual compiled runtime functions and links a small
exception shim. Its 137,781 checks establish native values and error text; they
do not test the complete runtime unwinder, GC, or performance. Full-runtime JIT,
AOT, GC-stress and sanitizer regressions are separate validation linked from the PR.

## Integer text conversion

`str(int)` and `int(str, base)` moved from `runtime.c` to `runtime.py` after the migration
above. Their workload is [`int_text.py`](int_text.py), a separate source so that
`workload.py` keeps the hash the first report names. `compare.py` selects it for these
cases:

| Case | Default iterations | Work measured |
|---|---:|---|
| `str-int` | 20,000,000 | `str()` of ints of 1 to 19 digits, both signs |
| `str-int-short` | 20,000,000 | `str()` of ints of 1 to 4 digits, both signs |
| `int-str` | 20,000,000 | `int(s, 10)` of the same numbers' decimal digits |
| `int-str-short` | 20,000,000 | `int(s, 10)` of 1 to 4 decimal digits |
| `int-str-hex` | 20,000,000 | `int(s, 16)` of the same numbers' hex digits |
| `int-str-padded` | 20,000,000 | `int(s, 10)` with a space before and a newline after |

The 4,096 numbers and their texts are made before the timed region. Each iteration reads
one of them; `str()` takes a value that also depends on the iteration, and the length and
last byte of its result enter the checksum.

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases str-int str-int-short int-str int-str-short int-str-hex int-str-padded \
  --json /tmp/int-text.json
```

The [recorded report](int-text.json) compares baseline
`d35417c967f25ac699bb713f4c796dfaf2c57fac` with
`094d880c35b3c06cb68801bc03c9b2426e555794`, both from clean checkouts with freshly
bootstrapped compilers, on CPython 3.13.16 and LLVM 18.1.3. The host is a shared four-CPU
Linux x86-64 virtual machine (an Intel Xeon whose model the host does not name); the run
was pinned to CPU 2 and the load average was 0.92 when it began.

| Workload | AOT after / C | JIT after / C | AOT ns per iteration, C to after |
|---|---:|---:|---:|
| `str-int` | 0.628 | 0.622 | 55.7 to 34.9 |
| `str-int-short` | 0.455 | 0.427 | 44.5 to 20.5 |
| `int-str` | 0.634 | 0.673 | 42.1 to 26.6 |
| `int-str-short` | 0.744 | 0.797 | 22.1 to 16.4 |
| `int-str-hex` | 0.410 | 0.436 | 57.7 to 23.6 |
| `int-str-padded` | 0.637 | 0.662 | 43.8 to 27.9 |

Ratios are medians of seven alternating pairs, and the times are medians of the kernel
timer divided by the iterations, loop included. Every pair of every case has a ratio below
1; the largest is 0.804 (`int-str-short`, JIT). Collections and managed-heap peaks are
equal in both versions: 23 and 19 collections with a 32.8 and 32.9 MiB peak for the two
`str()` cases, none for the others.

The AOT executable grows from **140,536 to 145,416 bytes** (+4,880; +3.5%), and its text
from 100,945 to 102,313 bytes (`size`). By symbol (`nm -S`), `pys_int_str` grows by 576
bytes and `pys_str_int` by 95; 618 are `pys_str_cat`, which builds the message for a
number past CPython's 4,300 digits and which this program did not link before.

The hex case gains most because the digit's value is selected from its two readings,
digit and letter, where the C helper branched on them. A variant that branched ran the
decimal cases about 6% faster and the hex case about twice as slow as the recorded one.
That comparison was three runs of each variant on the same host and is not in the report.

## List reductions and path joins

`any()` and `all()` of a list of ints or bools, `sum()` of ints from a float start and
`os.path.join`'s step for two parts moved from `runtime.c` to `runtime.py`. Their workload
is [`reductions.py`](reductions.py), which also times `str.join` and the join of a slice:
those two stayed as they were, for the reason below. `compare.py` selects it for these
cases:

| Case | Default iterations | Work measured |
|---|---:|---|
| `ints-any-all` | 400,000 | `any()` of 4,096 ints whose last alone is nonzero, and `all()` of 4,096 ones |
| `ints-any-all-short` | 200,000,000 | `any()` and `all()` of one of eight lists of 0 to 8 ints |
| `ints-sum-float` | 400,000 | `sum(xs, start)` of 4,096 ints from a float start |
| `join` | 800,000 | `", ".join()` of 256 strs of 1 to 3 bytes |
| `join-bytes` | 400,000 | `"".join()` of 1,024 strs of 1 or 2 bytes |
| `join-slice` | 1,200,000 | `"-".join(xs[lo:-1])` of 251 to 255 strs of 2 or 3 bytes |
| `path-join` | 60,000,000 | `os.path.join(a, b)` of 8 first parts and 7 second parts |

The lists and strs are made before the timed region. Each iteration changes one item of a
list it scans or joins, or takes its operands by the iteration, so that no result can be
computed once.

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases ints-any-all ints-any-all-short ints-sum-float join join-bytes join-slice path-join \
  --json /tmp/reductions.json
```

The [recorded report](reductions.json) compares
`71aac074336821a03589401cf7fa61db73fce2e3` with
`c1b9fc13aa19ad4d4d48cae76fa8d83da17d218c`, both from clean checkouts with freshly
bootstrapped compilers, on CPython 3.13.16 and LLVM 18.1.3, on the host of the integer text
report. The run was pinned to CPU 2 and the load average was 1.04 when it began.

| Workload | AOT after / before | JIT after / before | AOT ns per iteration, before to after |
|---|---:|---:|---:|
| `ints-any-all` | 0.999 | 1.002 | 2,213 to 2,223 |
| `ints-any-all-short` | 0.898 | 0.942 | 3.64 to 3.23 |
| `ints-sum-float` | 1.001 | 1.001 | 2,111 to 2,112 |
| `join` | 0.997 | 0.999 | 1,198 to 1,195 |
| `join-bytes` | 1.007 | 1.001 | 2,437 to 2,458 |
| `join-slice` | 1.005 | 1.000 | 803 to 817 |
| `path-join` | 0.993 | 1.003 | 21.9 to 21.9 |

Ratios are medians of seven alternating pairs, and the times are medians of the kernel
timer divided by the iterations, loop included. Single pairs range from 0.801 to 1.141
but for one JIT pair of `ints-sum-float` at 1.326, whose other six are 0.986 to 1.012.
Collections and managed-heap peaks are equal in both versions: none for the three cases
of ints, and 30, 15, 36 and 58 collections with a 34.0 MiB peak for `join`, `join-bytes`,
`join-slice` and `path-join`. The AOT executable is 154,840 bytes in both.

### The join that was not moved

`7e438c6486cea16293b6f3ca0735f1b5ba8ce2e3` also moved the join of a slice, giving it and
`str.join` one loop in `runtime.py` that indexes the list from the slice's first item to
its last. The [report of that tree](reductions-shared-join.json), against the same
baseline on the same host (load average 0.51), shows the cost of indexing each item
where `pys_str_join` iterates its list and `runtime.c`'s slice form passes it a view of
the items:

| Workload | AOT shared loop / before | JIT shared loop / before |
|---|---:|---:|
| `join` | 1.266 | 1.268 |
| `join-bytes` | 1.500 | 1.484 |
| `join-slice` | 1.365 | 1.366 |

`str.join` and its slice form are therefore as they were before, and the three join cases
of the first table compare the same code.

## Numeric helpers

`math.hypot`, `math.dist` and `math.fma`, `pow(a, b, m)`, `round(x, n)` of an int and `sum()`
of ints from an int start moved from `runtime.c` to `runtime.py`, with the primitives they
need: the high half of a 128-bit product and the remainder of a 128-bit dividend, a float's
bits, and `fma`, the square root and division as IEEE 754 defines them. Their workload is
[`numeric.py`](numeric.py), which `compare.py` selects for these cases:

| Case | Default iterations | Work measured |
|---|---:|---|
| `hypot` | 60,000,000 | `math.hypot(x, y)` of two of 1,024 floats |
| `hypot-3` | 30,000,000 | `math.hypot(x, y, z)`, whose coordinates the program first puts in a list |
| `dist-3` | 40,000,000 | `math.dist(p, q)` of two of 64 lists of 3 floats |
| `dist-64` | 4,000,000 | `math.dist(p, q)` of two of 16 lists of 64 floats |
| `fma` | 150,000,000 | `math.fma(x, y, z)` of three of 1,024 floats |
| `powmod` | 3,000,000 | `pow(a, b, m)` of 63 bases below 2**63, 7 exponents (two negative) and 4 moduli of 61 to 63 bits |
| `powmod-31` | 3,500,000 | the same with 4 moduli of 30 and 31 bits |
| `round-int` | 70,000,000 | `round(x, n)` of one of 4,096 ints, `n` from -1 to -9 |
| `ints-sum` | 900,000 | `sum(xs, start)` of 4,096 ints from an int start |

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases hypot hypot-3 dist-3 dist-64 fma powmod powmod-31 round-int ints-sum \
  --json /tmp/numeric.json
```

The [recorded report](numeric.json) compares
`d526f148f3d5c61a229b6f736be2e8fa0956e1cc` with
`a76bd5ae2d5e6450440ac552e1e3e53ba0807d66`, both from clean checkouts with freshly
bootstrapped compilers, on CPython 3.13.16 and LLVM 18.1.3. The host is again a shared
four-CPU Linux x86-64 virtual machine (an Intel Xeon whose model the host does not name);
the run was pinned to CPU 2 and the load average was 0.72 when it began.

| Workload | AOT after / before | JIT after / before | AOT ns per iteration, before to after |
|---|---:|---:|---:|
| `hypot` | 0.709 | 0.728 | 19.9 to 14.1 |
| `hypot-3` | 0.477 | 0.566 | 57.3 to 27.2 |
| `dist-3` | 0.850 | 0.854 | 24.3 to 20.7 |
| `dist-64` | 0.995 | 1.041 | 222 to 224 |
| `fma` | 0.767 | 1.006 | 7.42 to 5.70 |
| `powmod` | 0.821 | 0.816 | 321 to 264 |
| `powmod-31` | 0.874 | 0.857 | 277 to 243 |
| `round-int` | 0.804 | 0.766 | 14.9 to 12.0 |
| `ints-sum` | 0.994 | 1.013 | 1,139 to 1,086 |

Ratios are medians of 7 alternating pairs, and the times are medians of the kernel
timer divided by the iterations, loop included. Single pairs range from 0.466 to 1.057.
`hypot` and `dist` no longer copy their coordinates: they read them once for the largest
and once for the sum. `dist-64` therefore makes no collection and peaks at 1.1 MiB of
managed heap, where `runtime.c`'s copy of more than 16 coordinates gave 61 collections and
a 33.1 MiB peak. In AOT its second reading costs what the copy did; under the JIT it is
4% slower (215 to 222 ns per iteration). The 64 collections of `hypot-3` are those of
the list the program makes for each call, in both versions; the other cases make none.
The AOT executable is 149,680 bytes before and 150,016 after.

## Scalar integer helpers

[`integers.py`](integers.py) times one operation per iteration over 256 signed
inputs. The two true-division cases cover small operands that convert to floats
exactly and operands above 2**53 that require a correctly rounded quotient.
Right shifts include counts above 63, and left shifts stay within the signed
64-bit range. The harness checks each integer sum or hexadecimal float sum
against CPython before recording the paired timings.

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases floordiv modulo lshift rshift bit-length bit-count idiv-small idiv-wide \
  --json /tmp/integer-helpers.json
```

On an idle Linux x86-64 host (four Intel Xeon cores, load average 0.5), the benchmark
compared the C helpers at `b34c6def` with the subset helpers at `8749496b`, whose compiler
and runtime sources are those of `88acad77`. Both clean trees used CPython 3.13.16 and LLVM
18.1.3. Each value is the median of seven paired ratios, candidate time divided by baseline
time, pinned to CPU 2. Each workload produced the CPython checksum in both modes.

| Workload | AOT after / C | JIT after / C | AOT ns per iteration, C to after |
|---|---:|---:|---:|
| Integer floor division | 0.992 | 0.999 | 2.64 to 2.62 |
| Integer remainder | 0.988 | 1.003 | 2.64 to 2.61 |
| Left shift | 0.846 | 0.867 | 1.71 to 1.44 |
| Right shift | 0.999 | 0.998 | 1.05 to 1.05 |
| Bit length | 0.987 | 0.975 | 0.70 to 0.69 |
| Bit count | 1.001 | 1.107 | 1.28 to 1.28 |
| True division, small operands | 0.800 | 1.002 | 1.31 to 1.05 |
| True division, large operands | 0.535 | 0.602 | 8.88 to 4.74 |

Single pairs range from 0.532 to 1.133; the [recording](integers-wall.json) preserves
them all. Floor division, remainder and right shift take the time they took in C. Left
shift and true division are faster, large operands by almost half: one 128-bit division
and a multiplication replace a division and a remainder.

`bit_count` under the JIT is 10% slower here, although the helper's machine code is the same
in both runtimes. Moving the benchmark's kernel function to the front of its source changes
the ratio to 0.92, so the difference is where the program's code lands, not the helper.

An earlier recording, made on a shared host at a load average of 10, put AOT floor
division at 1.43 and JIT right shift at 1.20. Neither reproduces on an idle host.

The [full Lean run for the measured compiler](https://github.com/den-run-ai/pystachy/blob/52e2f31aec23695d5db646b6917bbf6cff791561/tools/lean_boundary/REPORT.md)
covers all 3,169 programs in that checkout. Its 3,020 unproved obligations and
the incomplete null check for `bytearray_methods.py` match the previous report.
The pinned link keeps this result tied to the source used for the timings.

## List and str operations

The list header and item array code, the list searches, and `str` concatenation and
repetition moved from `runtime.c` to `runtime.py` on its [machine-memory primitives](../../docs/runtime-in-subset.md#machine-memory).
Their workload is [`lists.py`](lists.py), which `compare.py` selects for these cases:

| Case | Default iterations | Work measured |
|---|---:|---|
| `list-append` | 200,000,000 | appends to a list of ints that is cleared every 4,096 items |
| `list-append-str` | 100,000,000 | appends to a list of strs cleared every 48 items: inline items, then an array |
| `list-short` | 40,000,000 | a list display of two ints, one append, a read and `len()` |
| `list-stack` | 150,000,000 | two appends and two pops |
| `list-pop-front` | 100,000,000 | `pop(0)` and an append on a queue of 64 ints |
| `list-insert` | 60,000,000 | `insert` at index 0 or 1 of a list cleared every 64 items |
| `list-slice` | 30,000,000 | a slice of 24 of 128 ints |
| `list-slice-step` | 30,000,000 | a slice of every fifth of 128 ints |
| `list-extend` | 20,000,000 | `extend` by 128 ints, the list cleared past 2,048 |
| `list-reverse` | 10,000,000 | a copy of 128 ints, reversed |
| `list-index` | 150,000,000 | checked reads and writes by a varying index, negative ones too |
| `list-add` | 6,000,000 | `+` of two lists of 128 ints and of two of 256 strs |
| `list-mul` | 8,000,000 | `*` of 128 ints by 3, and `*=` of 16 zeros by 2 |
| `list-set-slice` | 15,000,000 | two slice assignments that shrink and grow the list, and a slice deletion |
| `list-in` | 10,000,000 | `in` on 128 ints, every other query present |
| `list-in-str` | 4,000,000 | `in` on 32 strs, half of the queries present |
| `list-find` | 5,000,000 | `index` and `count` of an int among 128 |
| `list-remove` | 8,000,000 | `remove` of one of the first 64 of 128 ints, and an append |
| `list-range` | 10,000,000 | `list(range(a, a + 40, 3))` |
| `list-bytes` | 8,000,000 | `list()` of 96 bytes |
| `str-add` | 60,000,000 | `+` of two of 256 short strs |
| `str-cat` | 30,000,000 | an f-string of three strs and two separators |
| `str-mul` | 20,000,000 | a short str times 7, plus a one-byte str times 0 to 15 |

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases list-append list-append-str list-short list-stack list-pop-front list-insert \
          list-slice list-slice-step list-extend list-reverse list-index list-add list-mul \
          list-set-slice list-in list-in-str list-find list-remove list-range list-bytes \
          str-add str-cat str-mul \
  --json /tmp/lists.json
```

The [recorded report](lists.json) compares
`4998521d28413c6e32506105f836b6db9afeb1d7` with
`15d25badf0fc3dffe9ce5a6397e1681396ea3499`, both from clean checkouts with freshly
built compilers, on a Linux x86-64 host of four Intel Xeon cores with CPython 3.13.16 and
LLVM 18.1.3. The run was pinned to CPU 2 and the load average was 0.71 when it began.
Each workload produced the CPython checksum in both modes.

| Case | AOT after / C | JIT after / C | AOT ns per iteration, C to after |
|---|---:|---:|---:|
| `list-append` | 0.998 | 1.047 | 1.35 to 1.35 |
| `list-append-str` | 0.945 | 0.949 | 5.08 to 4.76 |
| `list-short` | 1.005 | 0.936 | 10.56 to 10.77 |
| `list-stack` | 1.014 | 0.844 | 7.61 to 7.80 |
| `list-pop-front` | 0.980 | 0.980 | 11.00 to 10.78 |
| `list-insert` | 1.004 | 0.990 | 9.32 to 9.35 |
| `list-slice` | 1.005 | 0.990 | 24.25 to 24.05 |
| `list-slice-step` | 0.887 | 0.869 | 35.96 to 31.90 |
| `list-extend` | 1.000 | 1.000 | 98.32 to 98.40 |
| `list-reverse` | 1.044 | 0.963 | 122 to 130 |
| `list-index` | 1.004 | 1.036 | 3.02 to 3.05 |
| `list-add` | 1.000 | 0.931 | 364 to 382 |
| `list-mul` | 1.034 | 0.977 | 307 to 298 |
| `list-set-slice` | 0.844 | 0.950 | 76.00 to 64.70 |
| `list-in` | 0.988 | 0.971 | 37.20 to 37.05 |
| `list-in-str` | 0.924 | 0.952 | 42.49 to 39.22 |
| `list-find` | 1.011 | 1.002 | 50.48 to 50.98 |
| `list-remove` | 0.966 | 0.981 | 24.47 to 23.63 |
| `list-range` | 1.001 | 1.012 | 24.23 to 25.13 |
| `list-bytes` | 0.975 | 1.041 | 114 to 112 |
| `str-add` | 0.975 | 0.956 | 14.46 to 14.07 |
| `str-cat` | 0.969 | 1.032 | 32.34 to 31.28 |
| `str-mul` | 0.997 | 1.009 | 51.64 to 51.68 |

Ratios are medians of 7 alternating pairs. Single pairs range from 0.755 to 1.389: the host
was shared, and one side's times for a case that allocates in every iteration differ by up
to half between pairs. An earlier recording of the same commits, taken while the host was
busier, is not kept: its medians moved by up to 16% in four cases, each of which measured
within 2% when run again alone. In AOT, where LLVM inlines these functions into the
program, every case is within 5% of the C code or faster. Under the JIT, which calls them,
the medians range from 0.84 to 1.05. The AOT executable of the workload is 163,824 bytes
before and 168,680 after.

The first version of this code was up to 20% slower under the JIT. It kept a list's
length in a local across the call that grows the list; `runtime.c` reads the field again
after that call. A value that lives across a rarely made call costs the common path a
saved register, so `runtime.py` now follows `runtime.c`'s statements there.

## Sets

A set's table moved next: the probes, insertion, removal, rebuilds, merges, differences,
comparison, iteration and `pop`. Their workload is [`tables.py`](tables.py):

| Case | Default iterations | Work measured |
|---|---:|---|
| `set-add` | 150,000,000 | adds to a set of ints that is cleared every 4,096 elements |
| `set-has` | 150,000,000 | `in` on 1,024 ints, half of the queries present |
| `set-has-large` | 60,000,000 | `in` on 1,048,576 ints, at random: each probe misses the cache |
| `set-churn` | 15,000,000 | an add and a discard among 1,024 ints, whose dummies make the table rebuild |
| `set-str` | 50,000,000 | an add and an `in` among 256 strs, the set cleared every 1,024 |
| `set-tuple` | 40,000,000 | `in` and add of a pair of ints, which `runtime.c` still compares |
| `set-algebra` | 150,000 | `\|`, `&`, `-` and `^` of two sets of 192 ints |
| `set-iterate` | 1,500,000 | a loop over 1,024 ints |
| `set-update-list` | 500,000 | `update` with a list of 128 ints, then `difference_update` with 40 |
| `set-pop` | 500,000 | `set()` of a list of 128 ints, then `pop` until it is empty |
| `set-compare` | 1,500,000 | `==`, `<=` and `isdisjoint` on sets of 192 ints |

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases set-add set-has set-has-large set-churn set-str set-tuple set-algebra \
          set-iterate set-update-list set-pop set-compare \
  --json /tmp/sets.json
```

The [recorded report](sets.json) compares
`e124b71e1ef13dde1afad24bb747bb1621285262` with
`595111584b8109e48bd9e72d37a9318315a4030b`, both from clean checkouts with freshly
built compilers, on the same host, CPython and LLVM as the lists' report. The run was
pinned to CPU 2 and the load average was 0.49 when it began. Each workload produced the
CPython checksum in both modes.

| Case | AOT after / C | JIT after / C | AOT ns per iteration, C to after |
|---|---:|---:|---:|
| `set-add` | 1.003 | 1.013 | 7.88 to 7.77 |
| `set-has` | 1.028 | 1.003 | 4.11 to 4.22 |
| `set-has-large` | 1.006 | 1.009 | 14.98 to 15.48 |
| `set-churn` | 1.088 | 1.073 | 85.61 to 94.32 |
| `set-str` | 0.957 | 1.103 | 8.58 to 8.20 |
| `set-tuple` | 1.030 | 1.009 | 19.33 to 19.66 |
| `set-algebra` | 0.998 | 1.027 | 6981 to 6840 |
| `set-iterate` | 0.991 | 1.006 | 835 to 828 |
| `set-update-list` | 0.929 | 0.980 | 1702 to 1484 |
| `set-pop` | 0.959 | 1.104 | 1705 to 1624 |
| `set-compare` | 0.947 | 0.975 | 952 to 895 |

Ratios are medians of 7 alternating pairs; single pairs range from 0.615 to 1.374 on this
shared host. Eight cases are within 3% of the C code or faster in AOT, and eight under the
JIT. `set-churn` is 9% slower in AOT and 7% under the JIT, and `set-str` and `set-pop` 10%
slower under the JIT alone. The runtime that the driver builds has the same instructions
for these functions as it had for the C ones: the lookup, the insertion, the rebuild and
the two entry points differ only in a signed test where C's was unsigned and in the name
they call for an element's equality. What differs is where the code lands. The lookup's
inner loop starts on a 64-byte boundary in the C build and 48 bytes past one in this
build, and the insertion's the other way round. The AOT executable of the workload is
169,912 bytes before and 169,840 after.

## Dicts

A dict's table moved after the sets': the entries and their index, the probes of int and
str keys, insertion, deletion, the rebuilds, `popitem`, the copies and merges, the views
and a loop's steps. Their workload is [`dicts.py`](dicts.py):

| Case | Default iterations | Work measured |
|---|---:|---|
| `dict-set` | 100,000,000 | stores into a dict of ints that is cleared every 4,096 keys |
| `dict-get` | 150,000,000 | `get` on 1,024 int keys, half of the queries present |
| `dict-get-large` | 60,000,000 | `in` and `[]` on 1,048,576 int keys, at random |
| `dict-str` | 60,000,000 | a word count: `get` and a store per str key |
| `dict-tuple` | 30,000,000 | `in` and a store of a pair of ints, which `runtime.c` still hashes and compares |
| `dict-churn` | 40,000,000 | a store and a `del` among 1,024 int keys, whose holes make the table rebuild |
| `dict-iterate` | 600,000 | a loop over the items of 1,024 int keys |
| `dict-copy` | 200,000 | `copy`, `update` and `dict()` of dicts of 192 int keys |
| `dict-pop` | 150,000 | `dict()` of 192 items, `pop` of 32, then `popitem` until it is empty |
| `dict-columns` | 300,000 | `list()` of the keys and of the values of 1,024 items |
| `dict-setdefault` | 60,000,000 | `setdefault` of 256 str keys, the dict cleared every 2,048 |

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases dict-set dict-get dict-get-large dict-str dict-tuple dict-churn dict-iterate \
          dict-copy dict-pop dict-columns dict-setdefault \
  --json /tmp/dicts.json
```

The [recorded report](dicts.json) compares
`e124b71e1ef13dde1afad24bb747bb1621285262` with
`11de952a4803d6dd62af3781f45ccb82299a06f9`, both from clean checkouts with freshly
built compilers, on the same host, CPython and LLVM as the lists' report. The run was
pinned to CPU 2 and the load average was 0.20 when it began. Each workload produced the
CPython checksum in both modes.

| Case | AOT after / C | JIT after / C | AOT ns per iteration, C to after |
|---|---:|---:|---:|
| `dict-set` | 0.992 | 0.986 | 15.08 to 15.07 |
| `dict-get` | 0.965 | 0.827 | 4.38 to 4.26 |
| `dict-get-large` | 0.878 | 0.939 | 26.79 to 23.51 |
| `dict-str` | 0.968 | 0.968 | 10.28 to 10.21 |
| `dict-tuple` | 1.004 | 1.008 | 16.47 to 16.60 |
| `dict-churn` | 0.920 | 0.937 | 22.45 to 20.66 |
| `dict-iterate` | 0.998 | 1.018 | 955 to 954 |
| `dict-copy` | 0.943 | 0.977 | 2691 to 2655 |
| `dict-pop` | 0.995 | 0.983 | 2128 to 2099 |
| `dict-columns` | 0.891 | 0.844 | 2855 to 2497 |
| `dict-setdefault` | 0.982 | 1.135 | 7.20 to 7.00 |

Ratios are medians of 7 alternating pairs; single pairs range from 0.636 to 1.194. In AOT
every case is within 0.4% of the C code or faster. Under the JIT all but one are within
2% or faster; `dict-setdefault` is 13.5% slower, and timed again alone 0.45 s against
0.51 s, although the runtime that the JIT links has the same calls for it as the C one
and the same str probe, instruction for instruction but for two loads that it hoists.
The AOT executable of the workload is 178,416 bytes before and 178,880 after.

A first version of this code was 20% slower than the C code for `dict-get` in AOT. Each
entry point hashed the key and then looked it up through two inlined functions, and each
tested the key kind: LLVM kept both tests and the paths between them. Each kind of key now
hashes and calls its own probe in one function, as `runtime.c`'s `dhfind` did.

## Descriptor walks

`repr()`, `==` and the orderings of a value that the compiler describes by its type
descriptor moved next: the walks of lists, dicts, sets, tuples, optional values and unions.
Their workload is [`walks.py`](walks.py):

| Case | Default iterations | Work measured |
|---|---:|---|
| `walk-repr-ints` | 800,000 | `repr` of a list of 64 ints |
| `walk-repr-strs` | 750,000 | `repr` of a list of 64 strs, some with a quote |
| `walk-repr-floats` | 250,000 | `repr` of a list of 64 floats |
| `walk-repr-nested` | 250,000 | `repr` of a dict of 16 lists of 4 tuples of an int and a str |
| `walk-eq-tuples` | 800,000 | `==` of two lists of 64 tuples, equal at every other iteration |
| `walk-eq-dicts` | 600,000 | `==` of two equal dicts of 16 lists of 16 ints |
| `walk-sort-tuples` | 50,000 | `sorted()` of 256 tuples of an int and a str |
| `walk-in-tuples` | 1,000,000 | `in` of a tuple in a list of 128 tuples |
| `walk-order-lists` | 6,000,000 | `<` of two lists of 32 ints that differ in their last item |

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases walk-repr-ints walk-repr-strs walk-repr-floats walk-repr-nested walk-eq-tuples \
          walk-eq-dicts walk-sort-tuples walk-in-tuples walk-order-lists dict-tuple set-tuple \
          list-find list-in list-remove \
  --json /tmp/walks.json
```

The [recorded report](walks.json) compares
`4cc273c688d63eb7f936c6106dcf9ff39baa82e1`, whose walks are `runtime.c`'s, with
`cd2f8ea55b208ecd6496c59b05fe896b95c6373b`, both with freshly built compilers, on the same
host, CPython and LLVM as the dicts' report. The run was pinned to CPU 2 and the load average
was 0.61 when it began. Each workload produced the CPython checksum in both modes.

| Case | AOT after / C | JIT after / C | AOT ns per iteration, C to after |
|---|---:|---:|---:|
| `walk-repr-ints` | 0.360 | 0.357 | 2526 to 935 |
| `walk-repr-strs` | 0.721 | 0.670 | 1523 to 1092 |
| `walk-repr-floats` | 1.013 | 1.015 | 3784 to 3781 |
| `walk-repr-nested` | 0.511 | 0.508 | 5476 to 2798 |
| `walk-eq-tuples` | 0.696 | 0.666 | 1080 to 752 |
| `walk-eq-dicts` | 0.623 | 0.517 | 1232 to 788 |
| `walk-sort-tuples` | 0.802 | 0.890 | 17362 to 14052 |
| `walk-in-tuples` | 0.976 | 0.917 | 891 to 852 |
| `walk-order-lists` | 0.502 | 0.438 | 132.8 to 66.4 |
| `dict-tuple` | 1.015 | 0.972 | 15.8 to 16.1 |
| `set-tuple` | 0.934 | 0.950 | 20.2 to 18.6 |
| `list-find` | 0.874 | 0.939 | 57.8 to 50.6 |
| `list-in` | 1.016 | 1.018 | 36.7 to 37.5 |
| `list-remove` | 0.881 | 1.036 | 24.2 to 21.5 |

Ratios are medians of 7 alternating pairs; single pairs range from 0.331 to 1.131. A list's
`repr` writes an int's digits into its text where the C code formatted each with
`snprintf`, and copies a str's printable runs at once. A container's item that is an int, a
bool or a str is compared without a call of the generic comparison, and a tuple's walk steps
past such an item's descriptor inline: lists and tuples compare 2 to 56% faster. A float's
`repr` is the same `pys_str_float` call in both. `dict-tuple`, `set-tuple` and the list
searches (whose items are ints, compared by their slots) are controls that the walks reach
only through a key's or an item's comparison; they are within 4% of the C code or faster.

A first version of this code compared lists and tuples 4 to 24% slower than the C code,
at fewer instructions than it: `eqitem` called `eqv` for every item, and a tuple's walk
called `pys_rt_skip` for every item's descriptor, where the C code had inlined `skip`.
Inlined into the list searches, the item comparison also made a search of a `list[int]` by
its slots 7% slower under the JIT; it is a function of its own again, as in `runtime.c`.

## Keys by descriptor

The hashes, comparison and probes of keys that a type descriptor describes moved next:
CPython's hashes of floats, tuples, frozensets and objects of a class with `__hash__`, a
tuple key compared item by item, and the probes of such keys in dicts and sets. Their
workload is [`keys.py`](keys.py):

| Case | Default iterations | Work measured |
|---|---:|---|
| `key-hash-tuples` | 100,000,000 | `hash()` of a tuple of three ints, from 256 |
| `key-str-pairs` | 45,000,000 | `in`, then a read or a store, in a dict of 64 `(int, str)` keys |
| `key-nested` | 15,000,000 | `in`, then an `add`, in a set of 32 tuples of an int and a pair of ints |
| `key-objects` | 45,000,000 | `in`, then a read or a store, in a dict of 128 objects whose class defines `__hash__` and `__eq__` |
| `key-hash-floats` | 150,000,000 | `hash()` of a float, from 512 |

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases key-hash-tuples key-str-pairs key-nested key-objects key-hash-floats dict-tuple \
          set-tuple dict-get set-has \
  --json /tmp/keys.json
```

The [recorded report](keys.json) compares
`d6c217147d7a93b23fbb629985928666e09a763e`, whose keys are `runtime.c`'s, with
`194c0712be664d51404e689699762d58959c051f`, both with freshly built compilers, on an x86-64
host (an Intel Xeon of family 6, model 173) with CPython 3.13.16 and LLVM 18.1.3. The run
was pinned to CPU 2 and the load average was 0.38 when it began. Each workload produced the
CPython checksum in both modes.

| Case | AOT after / C | JIT after / C | AOT ns per iteration, C to after |
|---|---:|---:|---:|
| `key-hash-tuples` | 0.980 | 0.784 | 9.01 to 9.02 |
| `key-str-pairs` | 0.932 | 0.965 | 17.0 to 15.9 |
| `key-nested` | 0.954 | 0.928 | 57.8 to 54.0 |
| `key-objects` | 0.942 | 0.948 | 21.2 to 20.0 |
| `key-hash-floats` | 0.935 | 0.925 | 3.94 to 3.69 |
| `dict-tuple` | 0.899 | 1.165 | 16.6 to 14.9 |
| `set-tuple` | 0.930 | 0.896 | 19.0 to 17.7 |
| `dict-get` | 0.985 | 0.944 | 4.30 to 4.26 |
| `set-has` | 1.037 | 1.015 | 3.93 to 4.07 |

Ratios are medians of 7 alternating pairs; single pairs range from 0.759 to 1.199. A
tuple's hash is CPython's tuplehash in one loop, which hashes an int item in place, and
`hash()` of a tuple and a set's hash of one enter that loop directly. A tuple key's items
that are ints, bools and strs are compared in the probe's loop; only another item calls a
comparison of its own. `dict-get` and `set-has` are controls whose int keys reach none of
this code; they are within 4% of the C code or faster.

`dict-tuple` under `run` is the exception, at 1.165 with 9% fewer instructions than the C
code (callgrind counts 755,643,943 against 831,218,242 for 2,000,000 iterations). That mode
runs the program cache's executable, which links the runtime's object. Built from the
`runtime.py` of `18d5ca8eb`, which calls `hitem` where this one calls `hdesc` (code that
the dict probes never reach), the executable runs the same number of instructions in each
function; only their addresses differ. Run directly and interleaved on CPU 2, nine runs
each, this commit's executable took a median 0.596 s and that one 0.478 s, against 0.513 s
for the C code's. With the runtime's object compiled with `-falign-loops=32`, both took
0.48 s (0.487 and 0.484 s). The difference is where the probe's loop lies, not its work;
aligning the runtime's loops is left to a change of its own, measured over every case.

A first version of this code hashed tuples 8 to 11% slower than the C code
(`key-hash-tuples` 1.114 under AOT, `set-tuple` 1.08 to 1.11), at nearly its instructions:
`hash()` and a set's hash called `hitem`, which saved six registers before its tail call of
the tuple's loop, where the C code had inlined that loop. `hdesc` tests for a tuple before
that dispatch: `set-tuple` and `key-hash-tuples` take 7% and 12% fewer instructions than the
C code.

## Dynamic values

`Any`'s `==`, `!=`, orderings, hashes and truth moved next: a box's comparison by its kind,
an int against a float, lists of boxes, objects whose class defines `__eq__` or `__lt__`, and
the probes of `Any` keys. Their workload is [`dynamic.py`](dynamic.py), which compiles with
dynamic `Any`:

| Case | Default iterations | Work measured |
|---|---:|---|
| `dyn-eq-mixed` | 250,000,000 | `==` of two of 256 `Any` ints, floats and strs |
| `dyn-order` | 250,000,000 | `<` of two of 256 `Any` ints and floats |
| `dyn-dict-keys` | 60,000,000 | `in`, then a read or a store, in a dict of `Any` ints and strs |
| `dyn-hash` | 200,000,000 | `hash()` of one of 256 `Any` ints, bools, floats and tuples |
| `dyn-in-list` | 7,000,000 | `in` of an `Any` int or str in a list of 32 |
| `dyn-truth` | 900,000,000 | the truth of one of 256 `Any` values of every builtin kind |
| `dyn-eq-objects` | 320,000,000 | `==` of two of 128 objects whose class defines `__eq__` |
| `dyn-sort` | 70,000 | `sorted()` of 256 `Any` ints and floats |

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases dyn-eq-mixed dyn-order dyn-dict-keys dyn-hash dyn-in-list dyn-truth \
          dyn-eq-objects dyn-sort key-objects dict-get \
  --json /tmp/dynamic.json
```

The [recorded report](dynamic.json) compares
`e831053bd66e9829fe89b20903130b7c5d28e5cc`, whose dynamic values are `runtime.c`'s, with
`9389dfc4ed442feead218595d478340f002db35c`, both with freshly built compilers, on the same
host, CPython and LLVM as the keys' report. The run was pinned to CPU 2 and the load average
was 0.52 when it began. Each workload produced the CPython checksum in both modes. The
instructions are callgrind's counts of each commit's AOT executable, over the whole process,
for the iterations given:

| Case | AOT after / C | JIT after / C | AOT ns per iteration, C to after | Instructions, after / C |
|---|---:|---:|---:|---:|
| `dyn-eq-mixed` | 1.116 | 0.979 | 3.57 to 3.93 | 0.973 (2,000,000) |
| `dyn-order` | 0.677 | 0.951 | 5.78 to 3.92 | 0.977 (2,000,000) |
| `dyn-dict-keys` | 0.891 | 0.951 | 18.0 to 15.8 | 0.994 (1,000,000) |
| `dyn-hash` | 0.921 | 1.011 | 4.95 to 4.57 | 1.003 (2,000,000) |
| `dyn-in-list` | 1.016 | 0.926 | 146 to 150 | 0.980 (100,000) |
| `dyn-truth` | 0.935 | 0.865 | 1.18 to 1.10 | 1.097 (4,000,000) |
| `dyn-eq-objects` | 1.061 | 1.083 | 2.76 to 2.83 | 0.998 (1,000,000) |
| `dyn-sort` | 0.976 | 0.970 | 15,300 to 14,800 | 0.981 (300) |
| `key-objects` | 1.045 | 0.912 | 19.7 to 20.8 | |
| `dict-get` | 1.119 | 1.189 | 4.25 to 4.75 | 1.000 (2,000,000) |

Ratios are medians of 7 alternating pairs; single pairs range from 0.656 to 1.219. Every case
but one runs within 3% of the C code's instructions. The exception is `dyn-truth`: `runtime.py`
tests a box's kind against each kind in turn, where the C code had a `switch`, and takes 10%
more instructions, yet runs faster in both modes. The times do not follow the instructions:
`dict-get` reaches none of this code, runs the same instructions (151,409,381 against
151,412,170) and reads 1.119 and 1.189, and `dyn-eq-mixed` is 12% slower under AOT at 3%
fewer instructions. That is where the runtime's loops lie: with them aligned to 32 bytes on
both sides, `dict-get` reads 0.982 and 1.022 and `dyn-eq-mixed` 1.016 and 1.037
([the alignment's measurements](https://github.com/den-run-ai/pystachy/blob/bba2804a0d056d98ee79297bd49f1584c3ec3599/bench/runtime_alignment/README.md)).
`dyn-eq-objects` stays 9 to 20% slower aligned, at the same instructions: its path, the
program's `__eq__` called through the runtime, holds no loop that alignment reaches.

## Dynamic containers

The `len()`, items, membership, slices and list methods of containers held in `Any` moved next,
with `dict.update`. Their workload is [`dyn_items.py`](dyn_items.py), which compiles with dynamic
`Any`:

| Case | Default iterations | Work measured |
|---|---:|---|
| `dyn-index` | 40,000,000 | `o[i]` of an `Any` list of 256 boxes |
| `dyn-index-native` | 50,000,000 | `o[i]` of a `list[int]` held in `Any`: its item's box from the identity companion |
| `dyn-store` | 60,000,000 | `o[i] = v` of an `Any` list |
| `dyn-in-tuple` | 15,000,000 | `in` of an `Any` int or str in a tuple of 16 |
| `dyn-in-dict` | 20,000,000 | `in`, then a read, of an `Any` dict of 64 ints and strs |
| `dyn-len` | 300,000,000 | `len()` of `Any` lists, dicts, tuples and strs |
| `dyn-slice` | 12,000,000 | `o[a:a + 8]` of an `Any` list and `s[a:a + 4]` of an `Any` str |
| `dyn-append-pop` | 25,000,000 | `o.append(i)`, then `o.pop()`, of an `Any` list |

```sh
taskset -c "$BENCH_CPU" python3.13 bench/runtime_subset/compare.py \
  --before "$BENCH_BASELINE" --after . --pairs 7 \
  --cases dyn-index dyn-index-native dyn-store dyn-in-tuple dyn-in-dict dyn-len dyn-slice \
          dyn-append-pop dict-get list-in \
  --json /tmp/dyn_items.json
```

The [recorded report](dyn_items.json) compares `9389dfc4ed442feead218595d478340f002db35c`,
whose containers in `Any` are `runtime.c`'s, with `dfe3e6efdaf5224f6611a3be5042d3e5fb344761`,
on the same host, CPython and LLVM as the dynamic values' report. The run was pinned to CPU 2
and the load average was 0.51 when it began. Each workload produced the CPython checksum in
both modes. The instructions are callgrind's counts of each commit's AOT executable, over the
whole process, for the iterations given:

| Case | AOT after / C | JIT after / C | AOT ns per iteration, C to after | Instructions, after / C |
|---|---:|---:|---:|---:|
| `dyn-index` | 1.024 | 1.039 | 7.25 to 7.41 | 1.000 (1,000,000) |
| `dyn-index-native` | 1.026 | 1.012 | 7.24 to 7.78 | 1.000 (1,000,000) |
| `dyn-store` | 1.004 | 1.042 | 5.29 to 5.18 | 1.000 (1,000,000) |
| `dyn-in-tuple` | 0.994 | 1.037 | 41.3 to 41.1 | 1.002 (500,000) |
| `dyn-in-dict` | 0.972 | 0.965 | 27.8 to 26.7 | 1.000 (500,000) |
| `dyn-len` | 1.325 | 1.108 | 1.00 to 1.34 | 1.002 (4,000,000) |
| `dyn-slice` | 1.093 | 0.971 | 42.5 to 46.5 | 0.986 (500,000) |
| `dyn-append-pop` | 1.057 | 1.015 | 14.6 to 15.4 | 1.000 (1,000,000) |
| `dict-get` | 0.996 | 0.838 | 4.87 to 4.84 | 1.000 (2,000,000) |
| `list-in` | 0.990 | 0.966 | 37.6 to 37.4 | |

Ratios are medians of 7 alternating pairs; single pairs range from 0.806 to 1.358. Every case
but `dyn-slice` runs within 0.2% of the C code's instructions, and `dyn-slice` runs 1.4% fewer.
The first measurement, of `dbea8127b`, read 1.126 and 1.373 for `dyn-store` at 12.5% more
instructions: `dyn_index`, which reads an `Any` index from its box, was called rather than
inlined, as its error messages were part of it. They are a cold function of their own since
`dfe3e6efd`.

The times that stray do so at the same instructions. With the runtime's loops aligned to 32
bytes on both sides ([#1791](https://github.com/den-run-ai/pystachy/pull/1791)'s change, applied
to each commit in local builds), `dyn-slice` reads 0.953 and 1.039, `dyn-index` 0.997 and 0.927
and `dyn-append-pop` 0.951 and 0.902. `dyn-len` stays at 1.326 under AOT: its loop is the
program's own, which that alignment leaves at LLVM's default. Both commits compile it to the
same 27 instructions, register names aside, but the program's `main` starts 0x130 bytes later,
which moves the loop's start from a 64-byte boundary to 48 bytes past one. Built with
`PYSTACHY_CFLAGS=-falign-loops=64` on both sides, which puts the loop on a 64-byte boundary in
each, `dyn-len` reads 0.995 (1.011 to 1.010 ns per iteration, 7 alternating AOT pairs).
