# v0.15.0-rc.1 bug bash: findings (W13)

Draft, updated as the run goes. Binaries under test are the published archives:

- rc.1: `pystachy-v0.15.0-rc.1-linux-x86_64.tar.gz`, sha256 `9de3e0b1...78168` (checked against
  the release's `.sha256`), `--version` reports commit `7b0139d8549a99c54e5cd20f753505b5de291c0d`.
- v0.14.0: `pystachy-v0.14.0-linux-x86_64.tar.gz`, sha256 `42b63ce0...52764`, commit `47db185ced3a`.
- CPython 3.13.18 (`python3.13 -I`), LLVM 18 from `/usr/lib/llvm-18/bin`, Linux x86-64.

Each probe ran under CPython, v0.14.0 `run`, rc.1 `run`; rc.1 matches were rerun as AOT
(`build` + executable), with `PYSTACHY_GC_STRESS_PROGRAM=1` and with `PYSTACHY_OPT=-all`.
Harness: `harness/diff.py`; per-probe classes are in `results.tsv`.

## Blocking findings

None found so far.

## Minor findings (rejections or diagnostics; none prints a wrong result)

Reductions are in `reductions/`. Each was reproduced at least twice with the rc.1 JIT.

| Id | Area (version) | Program | CPython | v0.14.0 | rc.1 |
|---|---|---|---|---|---|
| M1 | exception class with unannotated `__init__` (alpha.3), star call | `m1_exc_init_star_tuple_compiler_indexerror.py` | `(1,)` / `('x',)` | clean error: parameter 'a' needs an annotation | same error, then a compiler traceback `IndexError: pop from empty list` (expressions.py:1866 `gen_expr_now`) |
| M2 | starred generator expression into `print()` | `m2_print_star_genexpr_misleading_diag.py` | `0 1 4 9` | clear error: unpacking a Generator[int] ... not supported | misleading compile error `sequence item 0: expected str instance, int found` |
| M3 | `async def` returning a value or `None` explicitly | `m3_async_optional_return_diag.py` | `2` | async rejected | error says the coroutine "ends without a value elsewhere", but it ends with `return None`; the same `def` compiles |
| M4 | `queue` items (Any) passed to `reprlib.repr()` (both alpha.1) | `m4_queue_reprlib_dyn.py` | `[3]` | queue unsupported | error inside `lib/reprlib.py:196` (`_repr_iterable()` calls itself before a return) |
| M5 | class-body augmented assignment (alpha.1) | `m5_classbody_augassign_diag.py` | `3 aa` | rejected | `n *= 3` compiles, `s *= 2` is rejected with "not an augassign statement", which misstates the rule |
| M6 | `tempfile.NamedTemporaryFile("w+")` + `seek()` (alpha.2) | `m6_namedtemporaryfile_seek.py` | `hello` | unsupported call | error inside `lib/_pystachy_tempfile.py:187`: 'file' has no method 'seek' (`open(p, "w+").seek()` is unsupported in both releases) |
| M7 | `heapq.merge()` with no iterables (alpha.2 extended merge) | `m7_heapq_merge_noargs.py` | `[]` | rejected | error inside `lib/heapq.py:450`: cannot iterate over tuple[] |
| M8 | `async for` over a class whose `__aiter__` is `return self` unannotated (alpha.1) | `m8_async_for_aiter_unannotated.py` | `2 1 0` | asyncio unsupported | error: object from `__aiter__` "does not implement __anext__: NoneType"; annotating `-> "Countdown"` compiles and matches; the sync `__iter__` analog compiles unannotated |
| M9 | star import in an import cycle (alpha.2, #2155) | `m9_star_import_cycle_diag/` (run `main.py`) | `['EARLY']` | rejected | error says `'RESULT' of module sa is read here` at `from sa import *`; that name is not bound yet and CPython does not read it |
| M10 | assigning `e.args` of a user exception class | `m10_exc_args_assign_diag.py` | `('changed',)` | same message | error says "BaseException's attribute args is not supported (str(e) and repr(e) are)", outdated now that reading `e.args` works; for a builtin class the message is accurate ("assigning ... is not supported; reading them is") |
| M11 | `async def` method in a `Protocol` | `m11_protocol_async_method_diag.py` | `a` | asyncio unsupported | error calls it "unsupported decorator @async on read"; there is no decorator |
| M12 | run-time list unpacked into an `async def`'s parameters (alpha.2 star calls x alpha.1 coroutines) | `m12_star_list_into_async_def.py` | `3 7` / `3` | rejected | the `def` calls compile; `add(*xs)` of the `async def` is rejected ("unpacking a list[int] ... is not supported"); the same for `*map(...)`, where the message still says `list[int]` |

## Observed documented deviations (not findings)

- 64-bit `int` overflow in `int.from_bytes()` of 8 unsigned bytes past `2**63` and in `2**63`
  literals (probes k019, k040, d014).
- `queue.Queue().get()` on an empty queue raises `RuntimeError` where CPython blocks (l010).
- Items of an unannotated `queue.Queue()` are dynamic `Any` values: passing a `str` item to a
  parameter annotated `int` raises `TypeError`; CPython ignores the annotation (d016).
- Statically invalid calls (`f(*[1, 2, 3, 4])` with three parameters, keyword given twice) fail
  compilation before output; CPython raises `TypeError` at the call (k010, k028, s033, s034).
