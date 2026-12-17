# PR #2136 review: field holes (#118 step 2)

Head reviewed: `35fbc91e3` (main `537f0765b` merged in). gpt-6.3-astra (high effort) reviewed the diff
with the hole machinery's code ([astra-gpt-6.3.md](astra-gpt-6.3.md)); its 26 complete programs are
`probes/a*.py`, and `probes/p*.py` are the coordinator's. Each `.cpy` is CPython 3.13.18's output.
[results-35fbc91e3.txt](results-35fbc91e3.txt) is `runprobes.sh` on that head (JIT, AOT, JIT with
`PYSTACHY_GC_STRESS_PROGRAM=1`) and on the v0.12.0 release binary, LLVM 18.1.3.

## Blockers (newly accepted programs)

- `a01`: a fill nested in an outer fill's argument decides the field; the outer `extend` then copies
  float bits into the `list[int]`: prints `[1, 4612811918334230528]`.
- `a02`: the same with objects: an `Item` pointer is stored in a list allocated as `list[int]`, which
  the collector does not scan.
- `a03`: the same through a dict key: segfault (exit 139).
- `a05`, `a06`: `field_lookahead` recurses on `xs.extend(xs)` and on `a`/`b` filling each other:
  compiler `RecursionError`.

## Wrong decisions that reject (v0.12.0 rejects these too)

`a04` (a dry traversal decides `xs`), `a07` (a fill in a branch the specialization never compiles),
`a08` (a comprehension's variable read in the outer scope).

## Limitations

`a13` `.get()`, `a14` `.clear()`, `a15`/`a16` `extend` of a tuple or generator, `a17` a generator
reading the field, `a20` sibling classes' fills, `a22` an alias, `a23` a chained assignment, `p08` a
closure's fill, `p14` `if k not in self.by: self.by[k] = []`.

Items 5 and 6 of the review (an allocation in a template with an open return; boxing for `Any`
items) did not reproduce: `a09` to `a12` match in all three modes.
