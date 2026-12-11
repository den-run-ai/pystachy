# Review of the m1b patch (on 7090a58a9): no defects found

I found no concrete defect in any of the six items. Everything ran hosted under CPython 3.13.16 on private copies; nothing was built natively.

## Verdicts

1. **bytearray changes: match CPython 3.13.** `extend`, `+=`, `+` and `_setslice` with a bytearray value gave the same result or the same exception type and message as CPython, and as the old library, in 300,000 random cases.
   - Covered: self-extend with and without reallocation, `b += b` (BufferError when non-empty, no-op when empty), `b[a:b] = b`, steps of 0, ±1, ±2, ±3, 5 and ±10**18, `None` and out-of-range bounds, size mismatches, and an empty value on an extended slice.
   - Resolving the slice first is safe: `_span` depends only on `self._n`, and `_items` could not raise for a bytearray.
   - No two bytearrays share a writable buffer (the shared `b""` has capacity 0).
   - The recorded `.out` equals CPython's output.
2. **In-place `remap_locals`: safe.** A write ends at `sites[s] - d + newsize`, at most `sites[s] + oldsize`, the next unread byte, because `d >= 0` and no index grows. `d` equals the old `at - len(blocks)`, so `calls` move the same. In 60,000 random cases against the removed inline code, bytes and calls were identical (55,812 in place, 4,188 copying).
   - Covered: duplicate and unsorted calls, calls at or inside an index or past the end, stale `sites` items, and uleb boundaries at 128 and 16384.
3. **`live_after`: same least fixpoint.** Both versions iterate monotonically from `edge_uses`; the new one stops when a full pass leaves `live_out` unchanged. In 40,000 random graphs (self-loops, unreachable blocks, duplicates, `count` or `n` of 0), `members` and `fill` equalled the old lists with `LIVE_ROW_WORDS` at the default, 0 and 3.
4. **Spill-set keep loop: equivalent.** `values["%a{j}"] == j`, so `param[j]` matches the old name set. `i.keep` is reset before the loop, so the kept mark equals `name not in i.keep`. 100,000 random states gave identical keep lists.
5. **Module encoding and line rows: equivalent.** `base` and `starts` are the same numbers as before. Rows are sorted whenever an offset is not strictly greater than the last, so ties sort as before. 20,000 random `lines_section` inputs gave identical bytes.
6. **`temp_name` and the lookups: equivalent.** `local()` gives each name its own index, so `locals_.get` plus `is_value` selects exactly the old `values` keys. `temp_name` matched the old expression on 300,000 strings, including Unicode digits.

## Whole-module check

I ran the old and new emitters on the same module for all 3,631 programs in `tests/programs`, both with the new library.

- **Result:** 3,630 gave identical bytes in every configuration; none was refused.
- **Configurations:** `WASM_EH` legacy and standard, each with guest roots on and off, plus one run without line tables and one with `LIVE_ROW_WORDS=0`. I assumed these are your four settings.
- **Not compared:** `library/platform_tests.py` (my hosted setup rejected an import).
- **Other runs:** `tools.test_tir_wasm` passed (48 tests).

Functions I probed took only the in-place remap path; the copy path and `sorted_rows` rest on the unit test and my fuzzing.

## Notes that are not defects

- **Test gap:** in `bytearray_from_bytearray.py` every buffer stays within its initial capacity of 16, so neither `a.extend(a)` nor the direct slice path reallocates. A self-extend that grows the buffer would catch reading `other._b` before `_reserve`.
- **Already on HEAD:** `b[::0] = 5` raises TypeError where CPython raises ValueError for the zero step first.

## Files

Under `/tmp/claude-0/-home-user-pystachy/09d343ea-fbb6-5b52-973d-0a0d913d3548/scratchpad/consult/m1b/fable/`:

- `ba/harness.py`, `ba/remap_lib.py`: bytearray differential tests
- `fuzz/fuzz1.py`, `fuzz/fuzz2.py`: function-level fuzzing
- `drive/diffdrive.py`, `drive/corpus2.log`: whole-module driver and per-program results
