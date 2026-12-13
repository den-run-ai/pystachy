# Runtime loop alignment

The runtime's precompiled machine code starts each loop that LLVM aligns on a 32-byte
boundary (`-falign-loops=32`, where LLVM's default on x86-64 is 16): the JIT tier's object,
which the program cache's executables and the shared library link, and the AOT tier's. The
aim is paired benchmarks of runtime changes that report the change rather than where its
hot loops landed. The evidence below is mixed: alignment halves the placement effects in
the comparisons that prompted it and narrows them on average, but it is a placement change
itself, which moves some of main's cases by up to 15% either way.

## What it costs

Of the JIT tier's object's 2,381 backward-branch targets, 1,121 start a 32-byte block after
the change and 600 before (1,174 started a 16-byte block). Its code grows from 491,112 to
502,896 bytes (2.4%), and the AOT executable of `bench/dictlookup.py` from 175,392 to
179,496 bytes (2.3%). Program code, an extension module and an AOT build without the
precompiled runtime keep LLVM's default.

## Measurements

All ran on one x86-64 host (an Intel Xeon of family 6, model 173) with CPython 3.13.16 and
LLVM 18.1.3, pinned to CPU 2, with a load average below 0.6 at the start of each.

### A runtime change, with and without alignment

The [first report](results/dynamic-plain-2026-11-30.json) compares `e831053bd` with
`fd3c26bb2`, which moves `Any`'s comparisons to `runtime.py` (branch
`claude/runtime-dynamic-values`). The [second](results/dynamic-aligned-2026-11-30.json)
compares the same pair with this branch's commit applied to each (local commits
`2de053684` and `a8059bec9`; the second is on `9389dfc4e`, which differs from `fd3c26bb2`
in `dyn-hash`'s checksum alone). Medians of 7 alternating pairs, after over before:

| Case | AOT, 16 bytes | AOT, 32 bytes | JIT, 16 bytes | JIT, 32 bytes |
|---|---:|---:|---:|---:|
| `dict-get` (no `Any`: a control) | 1.143 | 0.982 | 1.200 | 1.022 |
| `dyn-eq-mixed` | 1.125 | 1.016 | 0.994 | 1.037 |
| `dyn-dict-keys` | 0.825 | 1.034 | 0.965 | 0.930 |
| `dyn-order` | 0.675 | 0.846 | 0.933 | 0.939 |
| `dyn-eq-objects` | 1.080 | 1.200 | 1.090 | 1.093 |

The control's 14 and 20%, and `dyn-dict-keys`' 17%, came from where their loops lay; with
alignment both sides agree within 4%. `dyn-eq-mixed` runs 3% fewer instructions after the
change (callgrind: 137,574,091 against 141,588,951 for 2,000,000 iterations).
`dyn-eq-objects` runs the same (62,098,491 against 62,098,658) and is slower in both: its path
through the runtime holds no loop, which this change does not reach.

The same came up before: a dict probe whose code a change did not touch ran a median 0.596 s
at one placement and 0.478 s at another, at the same instructions in every function, and
0.487 and 0.484 s with 32-byte loops
([#1712's benchmark notes](https://github.com/den-run-ai/pystachy/blob/e831053bd66e9829fe89b20903130b7c5d28e5cc/bench/runtime_subset/README.md#keys-by-descriptor)).

### Placements of the same runtime

The program cache's executables of 15 workloads that time their own loops, built for main's
runtime and for this branch's with 0, 15, 16, 32 and 48 bytes of code before `runtime.c`'s
first function, which moves every function after it, and run 7 times each in a shuffled order
([report](results/placement-loops-2026-11-30.json)). The spread is the slowest placement's
median over the fastest's:

| | Mean spread | Largest | Cases narrower |
|---|---:|---:|---:|
| 16-byte loops (main) | 5.9% | 16.0% (`list-find`) | |
| 32-byte loops | 4.7% | 11.8% (`list-remove`) | 10 of 15 |

The dict, set and list cases mostly narrow (`list-find` 16.0 to 6.4%, `set-tuple` 11.3 to
3.5%, `set-str` 13.2 to 6.5%); `dict-churn`, `list-remove` and the int text cases widen
(`str-int` 1.7 to 6.3%). One placement's own runs vary by 4 to 50% from their fastest, so a
median of 7 holds a few percent of noise. A [first version of the test](results/placement-processes-2026-11-30.json),
which timed six `bench/*.py` programs as whole processes, is inconclusive: one placement's
runs varied by up to 30% (`sieve`, 137 to 197 ms), more than placements did.

### main's runtime benchmarks

[`bench/runtime_subset`](../runtime_subset/README.md)'s 38 cases on `4799a9bc5` against
`5dcded4ca` ([report](results/main-sweep-2026-11-30.json)): the geometric means of the
medians are 1.009 under AOT and 1.000 under the JIT. Single cases move both ways at the same
instructions, so alignment is a placement change too: `int-str-padded` 1.158 under AOT (each
pair 1.075 to 1.197; callgrind 109,527,506 against 109,378,305 instructions), `idiv-wide`
1.141 under the JIT, `power` 0.854 and `fma` 0.882 under the JIT.

## Reproduce

`compare.py`'s reports: `bench/runtime_subset/compare.py --before <tree> --after <tree>
--pairs 7`, as its README gives, with each tree's compiler built. The placements: insert
`__attribute__((used, noinline)) void pys_layout_pad(void) { __asm__ volatile(".skip N,
0x90"); }` after `runtime.c`'s first `#include`, run each workload once through `pystachy
run` with a cache of its own (`PYSTACHY_CACHE`), copy the program cache's executable, and
time the executables directly.
