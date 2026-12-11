# Review: emitter allocation change (step 5 diff, plus step 6 SparseSet/BitSet)

**Verdict: no output or error divergence found in step 5 or step 6.** One real defect in step 5 (quadratic time), which step 6 removes. Two smaller memory notes.

Compared: old = `a7e092ca2:wasm/tir_wasm.py`; step5 = the reviewed diff (identical to `tir_wasm_step5.py`); step6 = `tir_wasm_step6.py` (identical to the worktree file when copied). All runs under CPython; scripts in `consult/m1/fable/`.

## 1. Output or error divergence: none found

Demonstrated equal, old vs step5 and old vs step6:

- `register_colors` and `live_after_blocks`: 12,000 random functions (`diff1.py`), SSA and non-SSA, phis, check edges, slots, unnamed scratch locals between values, `LIVE_ROW_WORDS=0` on a fifth.
- `spill_sets` keeps per instruction: 8,000 random functions (`diff2.py`) with params, slots, `store`/`landing`, `vtuple.make` and `mach.addr`/`gen.promise`/`cast` base chains; 56,523 non-empty keep lists.
- Whole modules: the 35 IR texts in `tools/test_tir_wasm.py`, `tools/test_wasm_from_source.py` and `wasm/test_gc_packed.tir` under four settings (`e2e.py`): 108 modules byte-identical with identical `sites`, 32 identical `Refused` texts.

Checked by reading, no defect:

- `uleb_size(k)` equals what `uleb` writes for k >= 0; nothing truncates or swaps `self.code` mid-function.
- Every `self.locals` insert goes through `local()`, so `hi_locals` matches `locals.get(name + HI)`.
- Step 5's unconditional `base = values[at]` cannot raise: `bases` holds only operands in `values`, and all params are in `values`.
- `self.code` is not read after the body is assembled; `op()` only appends.
- `CAST_CODES` lists and cached `members()` lists are only read.
- The sort key `(most - degree) * n + k` orders as `(-degree, k)`, far below 2^63.

Step 6 points you asked about (`unit6.py`: 3,000 random operation sequences against a Python set, n from 0 to 2100 including word and summary boundaries):

- `SparseSet.discard` of the last member is correct: it writes the member onto itself, shrinks, and `has` turns false.
- Stale `where[]` after `clear()` is harmless: `has` needs `where[v] < size` and `items[where[v]] == v`, and `items[:size]` holds only members written since the clear.
- `BitSet.discard` keeps the summary exact: the summary bit equalled `row[k] != 0` after every operation, so `clear()` zeroes every non-zero word.
- Keep order is still increasing value number: `members()` matches `sorted(live)`, and `live` is not mutated during the keep loop.
- The read stamp and SparseSet's arbitrary order change only pair order and repeats, which the neighbour compaction and `taken` marking ignore.

## 2. State leaks: none

- `nsites` and `hi_locals` are reset in `emit_function`, so both emissions start clean.
- `local_sites` entries past `nsites` are never read; it only retains the longest function's size for the Emitter's life.
- `kept` is cleared per `spill` and not held afterwards.
- `layouts` is per Emitter; classes are complete before it is built.
- `OP_FIELDS`/`OP_KEYS` are process-global but derived only from the constant `OPS`.

## 3. Time and memory

**Step 5 is quadratic; step 6 fixes it.** `scale.py`: a chain of blocks with 4 values each, outputs equal across all three (seconds, colors / spill_sets):

| values | old | step5 | step6 |
|---|---|---|---|
| 10,000 | 0.02 / 0.02 | 0.10 / 0.05 | 0.02 / 0.03 |
| 20,000 | 0.04 / 0.04 | 0.36 / 0.16 | 0.05 / 0.06 |
| 40,000 | 0.11 / 0.08 | 1.34 / 0.56 | 0.11 / 0.14 |

Remaining in both versions:

- `live_after` allocates four rows of `count * width` words, up to 4 x 262,144 ints (about 8 MiB) per call however sparse liveness is, up to four calls per function. Old sets scaled with actual liveness. Bounded.
- Suspicion, not measured: the reused lists may save nothing. `pys_list_clear` calls `pys_list_empty`, which detaches storage and sets capacity 0 (runtime.py:4302, 4049), so `written`, `read`, `phis`, `kept` and `members(out)` regrow from empty after each `clear()`. For `ordered`, that may allocate more than the old single `sorted(live)`. An explicit count, as `nsites` does, avoids it.

## 4. Subset constructs new to this file

`int.bit_length()`, `word & -word`, an inner `for j` reusing the outer loop's `j` (spill_sets), a class field named `items`, and reuse after `list.clear()`.

A small program using all of these (`prog/shadow.py`) printed the same under CPython and under a native Pystachy (`pystachy run`, the Nov 29 binary in `/home/user/pystachy`, not the tree under review). Nothing else differs in kind from the old code.

## Not covered

- I did not confirm that any end-to-end input takes the second-emission (`late`) path.
- I ran no corpus comparison for step 6.
