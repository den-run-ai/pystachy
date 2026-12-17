## Release recommendation

**Hold for verification of one potential major bug in #2100.** The new optional-integer slice-bound path appears to raise `OverflowError` where CPython 3.13 clips oversized slice bounds. There is a closely related potential pre-existing bug for non-optional integers.

This is a static review of the supplied diffs and compatibility excerpts. I have not executed either Pystachy version. In particular, the implementation of `big_opt_narrow` is not included, so the predicted failure depends on it performing the checked narrowing described by the caller's comment.

Run both reproducers with **promoting ints enabled**, using the configuration used by #2100's tests. The supplied material does not specify the spelling of that configuration directive.

## 1. Major — Oversized optional bytearray slice bounds incorrectly overflow (#2100)

**Confidence:** High, subject to verification of `big_opt_narrow`.

```python
def step() -> int:
    print("step")
    return 0


def test(n: int | None) -> None:
    b = bytearray(b"abc")
    try:
        print(len(b[:n]))
    except OverflowError:
        print("overflow")

    try:
        print(len(b[n::step()]))
    except ValueError:
        print("zero step")
    except OverflowError:
        print("overflow")


test(1 << 80)
```

**Exact CPython 3.13 stdout:**

```text
3
step
zero step
```

**Predicted Pystachy rc.2 stdout:**

```text
overflow
overflow
```

**Why:** `src/pystachy_compiler/expressions.py`, `gen_slice_written`, around line 4024, adds:

```python
elif bv.t == BIGOPT:
    bv = self.big_opt_narrow(bv)
```

The accompanying comment explicitly describes narrowing the optional promoting integer in the same manner as a non-optional promoting integer, for which values beyond 64 bits cause `OverflowError`.

That is not CPython's slice semantics. CPython's `PySlice_Unpack` clips oversized integer bounds to the representable index range. An enormous positive stop therefore includes the whole bytearray, rather than raising an exception.

There is also an **evaluation-order consequence**. The compiler narrows each expression inside the loop that evaluates the slice components. An overflowing start can therefore prevent evaluation of the step expression. CPython evaluates all the component expressions before interpreting the slice, then checks the step before converting the start and stop.

**Release classification:** The `BIGOPT` handling is newly introduced by #2100. The preceding implementation appears to reject that type instead. A newly accepted program producing the wrong result meets the major-bug criterion, even without a v0.11 regression.

No supplied compatibility entry documents this overflow behavior.

**Suggested fix:** Use slice-specific saturating conversion instead of checked integer narrowing, preserving `None`. Ensure conversion does not introduce an exception before the remaining component expressions have been evaluated. Apply this consistently to `_getslice`, `_setslice` and `_delslice`, which share this lowering.

---

## 2. Pre-existing candidate — Non-optional promoting integer slice bounds have the same overflow problem

**Confidence:** High for the predicted behavior; v0.11.0 provenance needs confirmation.

```python
def test(n: int) -> None:
    b = bytearray(b"abc")
    try:
        print(len(b[:n]))
    except OverflowError:
        print("overflow")


test(1 << 80)
```

**Exact CPython 3.13 stdout:**

```text
3
```

**Predicted Pystachy stdout:**

```text
overflow
```

**Why:** The unchanged portion of `expressions.py::gen_slice_written` contains:

```python
if bv.t == "bool" or bv.t == BIG:
    bv = self.as_int(bv)  # (a promoting int is narrowed: past 64 bits, OverflowError)
```

This is the same semantic mismatch as finding 1, but for plain `int` rather than `int | None`.

**Release classification:** This behavior predates #2100, as demonstrated by the supplied diff. I cannot establish from that diff alone whether it also predates the v0.12 alphas. If v0.11.0 exhibits the same result, mark it **pre-existing** and do not independently block the release on it.

## Remaining review coverage

| Area | Result | Static review assessment |
|---|---|---|
| #2099 — Nested mixed displays, int/str/list/dict items and later mutation | No finding | The memoized result is restricted to dry compilation, with matching narrowing. The new path returns an undefined **compile-time placeholder**, not a cached runtime container or value. |
| #2097 — `__index__` returning a non-int, raising, or returning bool | No finding | The change delegates conversion to the existing `index_value` helper. Its implementation is not supplied, so exceptional-result handling remains unverified. |
| #2097 — `__mul__`/`__rmul__` priority | No finding | The repeat-count conversion is added in `gen_dyn_fallback`, rather than unconditionally before user-method dispatch. |
| #2097 — In-place repetition | No finding | The new `inplace` branch deliberately excludes converting a left-hand object into the repeat count of a right-hand sequence. I found no concrete counterexample in the supplied code. |
| #2097 — Dynamic bytearray slices with negative, `None`, or zero steps | No finding | The bytearray-specific arm converts the step first, followed by start and stop, and explicitly guards a zero step. |
| #2098 — Generator out-of-range items and exceptions midway through bytearray slice assignment | No finding | The change routes bytearrays through their own `_setslice` implementation instead of the general iterator slice-assignment lowering. Atomicity cannot be established without `_setslice` itself. |
| #2101 — `in`, `index`, `count`, `remove`, mutating or raising `__eq__`, NaN and nested lists | No finding | The diff broadens eligibility for the existing comparison scan. The scan, comparison implementation, length reloads and rooting behavior are not shown, so I cannot substantiate a mutation or identity failure. |
| #2104 — Walrus evaluation order, receiver rebinding and promoting-int list arguments | No finding | The receiver is already represented by `o`; the new path compiles argument expressions in source order and passes their resulting values into the recursive dispatch. No concrete double evaluation or receiver reload is apparent. |
| Promoting integers beyond 64 bits | **Findings 1–2** | Slice-bound narrowing is the concrete discrepancy identified above. |

## Release gate

I would prioritize the two reproducers in this order:

1. **Run finding 1 against rc.2.** If it compiles and prints the predicted overflow output, and there is no applicable documented deviation elsewhere in the compatibility reference, it is a release blocker under the stated rules.
2. Run both programs against v0.11.0 to establish provenance.
3. If finding 1 instead produces the exact CPython output, inspect `big_opt_narrow` for saturating behavior and withdraw that finding if confirmed.

I found no independently substantiated crash, bad-IR, memory-safety or GC-rooting failure in the supplied changes. That is not a certification of those properties: several relevant runtime and lowering implementations are outside the provided diffs.