# v0.15.0-rc.1 bug bash: findings (W13)

Research branch only (`claude/v015-rc1-bugbash`); never to be merged.

## Setup

- rc.1: published `pystachy-v0.15.0-rc.1-linux-x86_64.tar.gz`, sha256
  `9de3e0b1956ab35200d81a8770e0b16d76b3681183067f8ed33081ef86c78168` (matches the release's
  `.sha256`); `--version`: `v0.15.0-rc.1 (commit 7b0139d8549a99c54e5cd20f753505b5de291c0d)`.
- v0.14.0: published `pystachy-v0.14.0-linux-x86_64.tar.gz`, sha256
  `42b63ce002f53ed9a53c90cae0d10d88d1edb170874cf2bc84ef0f6694952764` (matches);
  `--version`: commit `47db185ced3ab685c46771344b1faa204b188acc`.
- CPython 3.13.18 (`python3.13 -I`), LLVM 18 (`/usr/lib/llvm-18/bin`), Linux x86-64, 4 cores.
- Each probe ran under CPython, v0.14.0 `run` and rc.1 `run`. Every rc.1 match was rerun as
  AOT (`build`, then the executable), with `PYSTACHY_GC_STRESS_PROGRAM=1` and with
  `PYSTACHY_OPT=-all`; separate `PYSTACHY_CACHE` per binary and mode, `PYTHONHASHSEED=0`.
  All rc.1 matches were also rebuilt AOT at `-O0` (`harness/aot_o0.py`).
- Harness: `harness/diff.py` (runs), `harness/reclassify.py` (classes, exact exit status),
  `harness/split.py`, `harness/cmp3.sh`, `harness/repro.sh`; generators `harness/genjoin.py`,
  `harness/genasync.py`.

## Result

**No blocking finding.** No regression from v0.14.0 and no wrong result, crash, abort or
typed-IR check error in a v0.15 feature.

### Counts, 912 hand-written probes (`results.tsv`)

| Class | v0.14.0 | rc.1 JIT |
|---|---:|---:|
| match | 224 | 702 |
| rejected at compile time | 679 | 199 |
| wrong (stdout or exit status differs) | 7 | 10 |
| crash (signal) | 2 | 0 |
| compiler exception (traceback) | 0 | 1 |
| typed-IR check error | 0 | 0 |

- Regressions (v0.14.0 matches, rc.1 does not): **0**.
- rc.1's 10 "wrong" rows are documented deviations (below); none is a silent miscompile.
- v0.14.0's 7 wrong and 2 crash rows are bugs that rc.1 fixes: #2276 closure reads after a
  rebind (s022, st05, st07, w020: v0.14.0 printed a pointer or segfaulted), the alpha.2 genexpr
  rebinding fix (fx13, fx16), the alpha.3 `except ... as x` fix (fx04, now rejected), Unicode
  format widths #514 (fx08) and `issubclass()` of a list subclass (c027).
- Of rc.1's 702 matches: AOT 702 match; AOT rebuilt at `-O0` 702 match; `OPT=-all` 702
  match; GC stress 701 match and 1 timeout (v004, 10,000 tasks: over the 120 s limit at stress
  interval 1; the 1,000-task variant passes in 6 s, so this is stress cost).

### Generated programs

| Set | Programs | rc.1 JIT / AOT / GC stress / OPT=-all |
|---|---:|---|
| `fuzz/` int/float joins (seed 7), ~49 guarded expressions each | 60 | 60 match in all four |
| `fuzz_async/fa11_*` task interleavings (seed 11) | 80 | 80 / 80 / 65 / 80 match |
| `fuzz_async/fa11_*_t0` same 15, deterministic timeout | 15 | 15 match in all four |
| `fuzz_async/fa23_*` task interleavings (seed 23) | 80 | 80 match in all four |
| `fuzz_class/` class and instance attribute write/read sequences (seed 5) | 60 | 60 match in all four (v0.14.0: 60 match) |

The 15 GC-stress differences of seed 11 all used `wait_for(sleep(5), 0.001)`, a wall-clock
timeout whose firing point moves when stress slows the program; with timeout `0`
(`call_soon`-scheduled) the same 15 programs match in every mode. Not a finding.

### Multi-module programs (`mprobes/`, 10)

rc.1: 7 match (async defs and a class with an async method in an imported module, class
attributes of an imported class, module globals mutated by tasks, cycle reads), 3 clean
rejections (one documented: an unannotated exception class of an imported module; M9 below).
No difference between JIT and AOT.

### AOT without Python or LLVM

Five AOT executables (asyncio queue, configparser, calendar, graphlib, Barrier) run under
`env -i PATH=/nonexistent` and match CPython; `ldd` shows only libc, libm and libgcc_s.

## Minor findings (not blocking: compile-time rejections and diagnostics)

Reductions in `reductions/`; `reductions/outputs.txt` records CPython, v0.14.0, rc.1 run twice
and rc.1 build for each. An issue search (open and closed) found no matching report.

| Id | Area | Reduction | CPython | v0.14.0 | rc.1 |
|---|---|---|---|---|---|
| M1 | exception class with unannotated `__init__` (alpha.3) built by `Err(*args)` over `[(1,), ("x", 2)]` | `m1_exc_init_star_tuple_compiler_indexerror.py` (6 lines) | `(1,)` `('x',)` | annotation error | same annotation error, then a compiler traceback `IndexError: pop from empty list` (`m1_full_compiler_traceback.txt`). Source: `self.making.pop()` in a `finally:` at `src/pystachy_compiler/expressions.py:1866` runs after the stack was emptied |
| M2 | `print(*(x * x for x in range(4)))` | `m2_...` | `0 1 4 9` | clear error ("unpacking a Generator[int] ... not supported") | misleading compile error `sequence item 0: expected str instance, int found` |
| M3 | `async def` with `return n` and an explicit `return None` | `m3_...` | `2` | async rejected | error says the coroutine "ends without a value elsewhere"; the same `def` compiles |
| M4 | `reprlib.repr()` of items from an unannotated `queue.Queue()` | `m4_...` | `[3]` | no queue | error inside `lib/reprlib.py:196` |
| M5 | class body `n = 1; n *= 3; s = "a"; s *= 2` (alpha.1) | `m5_...` | `3 aa` | rejected at `n *= 3` | `n *= 3` now compiles; `s *= 2` is rejected as "not an augassign statement", which misstates the rule |
| M6 | `NamedTemporaryFile("w+")` + `seek()` (alpha.2) | `m6_...` | `hello` | unsupported call | error inside `lib/_pystachy_tempfile.py:187` ('file' has no method 'seek'); `open(p, "w+").seek()` is unsupported in both releases |
| M7 | `heapq.merge()` with no iterables | `m7_...` | `[]` | library error | library error at `lib/heapq.py:450` |
| M8 | `async for` over a class whose `__aiter__` is an unannotated `return self` | `m8_...` | `2 1 0` | no asyncio | error: object from `__aiter__` "does not implement __anext__: NoneType"; `-> "Countdown"` makes it compile and match; the sync `__iter__` analog compiles unannotated |
| M9 | star import in an import cycle | `m9_star_import_cycle_diag/` | `['EARLY']` | same | error says `'RESULT' ... is read here` at `from sa import *`; RESULT is not bound yet and CPython does not read it |
| M10 | assigning `e.args` of a user exception class | `m10_...` | `('changed',)` | same | "BaseException's attribute args is not supported (str(e) and repr(e) are)": outdated now that reading works; builtin classes get the accurate message |
| M11 | `async def` method in a `Protocol` | `m11_...` | `a` | no asyncio | "unsupported decorator @async on read": there is no decorator |
| M12 | run-time list unpacked into an `async def`'s parameters | `m12_...` | `3 7` `3` | no asyncio | `def` calls compile; `async def` call rejected ("unpacking a list[int] ..."), also for `*map(...)`, where the message still says list[int] |
| M13 | `bool.from_bytes()` | `m13_...` | `True b'\x01'` | same | rejected as "'fn[b:bool]' has no method 'from_bytes'" (internal type name) |
| M14 | `IntEnum` member `.to_bytes()` | `m14_...` | `b'\x01\x02'` | same | "'Op' object has no method 'to_bytes'" |

Other clean rejections of common code (accurate messages): `asyncio.gather(*(coro(x) for x in
...))`, a bare `asyncio.Queue()`, `configparser`'s `cp.optionxform = str`, `print()` of a
`dict()` with `**` of two dicts, `ClassVar` in a dataclass, `@dataclass(slots=True)`.

## Documented deviations observed (rc.1 "wrong" rows)

- 64-bit `int`: `int.from_bytes()` of 8 unsigned bytes at or past `2**63`, `2**63` literals and
  `2**63 - 1` intermediates raise `OverflowError` (k019, k040, d014, tb05, tb07).
- `queue.Queue().get()` on an empty queue raises `RuntimeError`; CPython blocks (l010).
- Items of an unannotated `queue.Queue()` are dynamic `Any`: a `str` item passed to an `int`
  parameter raises `TypeError`; CPython ignores the annotation (d016).
- `e.args` of a `KeyError` with a `bytes` key raises `NotImplementedError` (h003).
- `gather(return_exceptions=True)` and `to_thread()` raise `NotImplementedError` (lim05, lim08).
- Compile-time "earlier errors" for statically wrong calls (k010, k028, s033, s034).

## Not covered

- Platforms other than linux-x86_64 (aarch64, macOS archives), PyPI and npm packages, Docker.
- `pystachy ext` (CPython extension modules), WebAssembly, `check` subcommand modes.
- Real threads, I/O streams, subprocesses (rejected by design); Ctrl-C/SIGINT paths.
- Timing-dependent asyncio (real delays) beyond a few probes; GC stress for AOT executables.
- Full traceback text of uncaught errors (only the final line and exit status compared).

## Issues filed (at the coordinator's request)

| Group | Findings | Issue |
|---|---|---|
| A | M1 | #2297 Stop the compiler traceback after an __init__ annotation error |
| B | M8, M3, M12, M11 | #2298 Compile async shapes whose sync twins compile |
| C | M2 | #2302 Compile print() of a starred generator with non-str items |
| D | M6 | #2299 Add seek() and tell() to text-mode files |
| E | M5, M9, M10, M13 | #2300 Name the actual cause in four compile errors |
| F | M4, M7, M14 | #2301 Compile reprlib, heapq.merge() and IntEnum.to_bytes() edges |

Each reduction was rerun on the rc.1 archive before posting (`issues/issue_repro.txt` holds the
outputs); each body passed `tools/check_submission.py`'s `validate()` before and after posting.
