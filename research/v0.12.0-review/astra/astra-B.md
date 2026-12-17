## Release review — #2057

**I would prioritize the dynamic-boxing and nested-layout cases below before signing off on rc.2.** There are two potential major-bug paths, one admission limitation, and one potentially pre-existing dynamic-storage problem.

This is a source review of the supplied diffs and compatibility reference. I have not executed either compiler version. The CPython outputs below are deterministic; the Pystachy outcomes are predictions to test, not observed failures. In particular, I would not count a speculative failure as an open release blocker until reproduced.

| Rank | Candidate | Severity if reproduced | Confidence |
|---|---|---|---|
| 1 | Nested unrelated container escapes the dynamic-boxing check | Major | Medium |
| 2 | Nested builtin subclass bases capture a provisional family layout | Major if wrong result, crash, or regression | Medium-low |
| 3 | A failure in one family disables an independent family | Minor, unless a regression | High for the retry behavior |
| 4 | Alias-only fallback still reaches an unsupported dynamic descriptor | Pre-existing candidate | Medium-low |

## 1. Nested unrelated container escapes the dynamic-boxing check

**Severity: Major candidate — runtime failure or wrong result; potentially a regression.**

```python
from typing import Any

class Row(list[int]):
    pass

rows: list[list[int]] = [[1]]
rows.append(Row([2]))

plain = [[[7]]]
out: list[Any] = plain[:]

print(type(rows[1]).__name__)
print(out[0][0][0])
```

**CPython 3.13 output:**

```text
Row
7
```

**Expected Pystachy failure:** The conversion of the unrelated `plain` slice to dynamic storage may fail at runtime, or produce a wrongly boxed nested item. The important distinction is that `plain` never contains a subclass object.

### Why

The new `declarations.py:bfamily_item()` rewrite applies recursively through composite type construction. With an active `list[int]` family, the physical types are approximately:

```text
U        = Row | list[int]
rows     = list[U]
plain    = list[list[U]]
plain[:] = list[list[U]]
```

The new protection in `dynamic.py:gen_dyn_fresh()` is:

```python
bfamily_unboxed(self, elem(t))
d = self.desc(elem(t), "repr")
```

But `builtin_bases.py:bfamily_unboxed()` only checks the immediate type:

```python
x = bfamily(self, t)
if x != "" and self.drying == 0 and ...:
    bfamily_retry(self)
```

Here the argument is `list[U]`, **not `U`**. The outer item is an ordinary list type, so the immediate family check does not recognize the tagged storage inside it.

The new helper's own comment identifies the underlying problem: the dynamic descriptor has no box layout for the family union. The supplied change does not recursively inspect the descriptor being constructed.

The decisive question is whether the existing descriptor-generation or runtime dynamic conversion code independently protects this nested case. Those implementations are not in the supplied diff.

**Useful control:** Reduce `plain` to `[[7]]` and the last expression to `out[0][0]`. That should exercise the immediate-family protection added by #2057, rather than the nested case.

If the nested program compiled and ran on v0.11.0 but is now rejected, that is also a release-blocking regression, even if the compiler avoids the runtime failure.

---

## 2. Nested builtin subclass bases can capture provisional family layouts

**Severity: Major candidate if it produces inconsistent layouts, a crash, a wrong result, or a v0.11.0 regression.**

```python
class Row(list[int]):
    pass

class Table(list[list[int]]):
    pass

class Book(list[list[list[int]]]):
    pass

rows = [[1]]
rows.append(Row([2]))

tables = [[[3]]]
tables.append(Table([[4]]))

plain = [[[5]]]
book = Book(plain)

print(type(rows[1]).__name__)
print(type(tables[1]).__name__)
print(book[0] is plain[0])
print(book[0][0][0])
```

**CPython 3.13 output:**

```text
Row
Table
True
5
```

**Expected Pystachy failure:** An inconsistent inferred base for `Book`, most likely surfacing as a conversion/layout error at `Book(plain)`. A more serious outcome would be accepting the constructor with incompatible source and destination item layouts.

### Why

The new code in `builtin_bases.py:gen_bbase()` publishes a provisional base before resolving an explicit indexed base:

```python
b = self.hint("base:" + c, bopen(kind, False))
self.bsub[c] = b
if n.kind == "index":
    ...
```

Meanwhile, `declarations.py:bfamily_item()` determines membership by evaluating **every** builtin subclass's base:

```python
family = [
    c for c in self.bsubn
    if c in self.classes and self.bbase(c) == x
]
```

Consider a pass in which both storage families have been learned. The intended layouts are approximately:

```text
R = Row   | list[int]
T = Table | list[R]

Row base   = list[int]
Table base = list[R]
Book base  = list[T]
```

There is a possible reentrant computation:

1. Begin resolving `Table`'s explicit base. Its provisional base is published.
2. Resolving its `list[int]` item invokes `bfamily_item()`.
3. The family scan starts resolving `Book`.
4. Resolving `Book` needs the family of `list[R]`.
5. That scan examines `Table`, whose cached base is still provisional.
6. `Table` can consequently be omitted from this family.
7. `Book` can finish with `list[list[R]]` rather than `list[T]`.

That is a materially different physical representation: a plain list pointer versus a tagged item representing that list pointer.

The admission take-back fix in `program.py` clears `self.bsub` when admission is undone. That addresses stale state **between admission and its retry**. It does not itself invalidate a dependent base computed from a provisional entry during one resolution.

Whether other inference passes repair this before emission is what this program tests. I would also try reversing the declarations of `Table` and `Book`: behavior dependent on their declaration order would be particularly strong evidence.

A clean compile-time rejection is only a major finding here if the v0.11.0 baseline accepted this program.

---

## 3. An unsupported operation in one family disables an unrelated family

**Severity: Minor admission limitation, unless demonstrated to be a v0.11.0 regression.**

```python
class Record(dict[str, int]):
    pass

class Special(list[int]):
    def __getitem__(self, i: int) -> int:
        return 99

def make_records(n: int):
    return [{"x": n} for _ in range(1)]

records = make_records(3)
records.append(Record({"x": 4}))

rows = [[1]]
rows.append(Special([2]))

plain = [[5]]
print(plain[0][:])
print(type(records[1]).__name__)
```

**CPython 3.13 output:**

```text
[5]
Record
```

**Expected Pystachy failure:** A compile-time rejection of the `records.append(...)` storage conversion, despite the only problematic operation being a slice of an unrelated plain list.

### Why

`variables.py:inferred_container_item()` learns family facts independently:

```python
key = "items:" + self.stable(old)
```

The program requires two independent facts, conceptually:

```text
items:dict[str,int]
items:list[int]
```

The `records` allocation is deliberately an opaque call result. It is not the identity-returning or module-binding-returning helper for which the older provenance mechanism is documented to work.

The separate `plain[0][:]` operation is valid on its actual object. But the widened `list[int]` family also contains `Special`, which overrides `__getitem__`. The compatibility reference explicitly excludes slices of a subclass defining that operation. This gives the compiler a reason to decline the wider list family.

The problem is the scope of the retry in `builtin_bases.py:bfamily_retry()`:

```python
active = [
    k for k in self.hint_scan("items:")
    if self.hint(k, "") != BFAMILY_OFF
]
...
for k in active:
    self.newhints[k] = BFAMILY_OFF
raise Rejoin()
```

It disables **all active families**, not just the family involved in the operation that failed. Unlike the unrelated list allocation, the opaque dict allocation may have no provenance-based fallback.

There is no physical-layout dependency between the two families in this program.

**Useful control:** Remove `Special`, `rows`, `plain`, and the first `print`. The remaining program specifically tests the opaque-call feature #2057 is intended to support.

This is not a release blocker merely because the combined program is rejected: the documented fallback and provenance limitations may permit the rejection, and v0.11.0 may already reject the opaque-call portion. It is nevertheless a concrete feature-composition limitation worth checking before stabilization.

---

## 4. Alias-only fallback can leave the dynamic descriptor problem in place

**Severity: Pre-existing candidate — verify against v0.11.0.**

```python
from typing import Any

class Row(list[int]):
    pass

rows: list[list[int]] = [[1]]
rows.append(Row([2]))

out: list[Any] = rows[:]

print(type(out[1]).__name__)
print(out[1][0])
```

**CPython 3.13 output:**

```text
Row
2
```

**Expected Pystachy behavior to check:** The correct supported outcomes are either the output above or a compile-time rejection of unsupported dynamic storage. The suspected failure is a runtime descriptor/boxing failure after the family retry.

### Why

This is different from finding 1: here the source really does contain a subclass.

The new dynamic guard checks both the family type and the state of its global fact:

```python
if (
    x != ""
    and self.drying == 0
    and self.hint("items:" + self.stable(x), "")
        not in ["", BFAMILY_OFF]
):
    bfamily_retry(self)
```

Initially the `rows[:]` conversion can trigger the retry. But the fallback only disables **by-type** widening. It does not eliminate the need for tagged slots in `rows` itself.

On a successful alias-only inference pass, `rows` could therefore still have type:

```text
list[Row | list[int]]
```

while its `items:` fact is `BFAMILY_OFF`. In that state the new helper does nothing, and `gen_dyn_fresh()` proceeds to descriptor construction.

The condition for being able to box the item should ultimately depend on its physical representation, not solely on how the representation was inferred.

I would initially classify a reproduced runtime failure here as potentially pre-existing because explicit/local tagged storage already existed before #2057. If another compiler check rejects this conversion, discard the finding: the rejection is documented.

---

## Remaining review coverage

These are negative findings from the supplied changes, not assertions that the entire existing implementation is correct.

| Area | Result |
|---|---|
| Subclass methods, properties, special-method overrides on retrieved items | **No finding.** The diff changes admission and item construction, not the existing union-member dispatch implementation. |
| `isinstance()` and `type()` | **No finding.** The new storage continues to use the existing closed-family union representation. |
| Identity and aliasing | **No finding** beyond the nested-layout candidate. `bfamily_held()` uses the existing `list_hold()` mechanism rather than explicitly copying the underlying container. Excluding known #2110 as requested. |
| Equality, reflected comparison, hashing | **No finding.** No change to their implementation is shown, and the reference specifically describes identity-aware comparisons across separate union boxes. |
| Slicing and copying | Findings 1, 3 and 4 concern interactions with wider storage. **No additional finding.** |
| Sorting, `+`, `*`, `in`, `index`, `remove` | **No finding.** The relevant existing comparison, search, sorting, and bulk-copy lowerings are not supplied. |
| Dict views and `dict.fromkeys()` | **No finding.** `gen_fromkeys()` explicitly boxes the value against the final dict value type. Boxing the default once is consistent with the required shared-default identity. |
| Dict construction from pairs | **No finding.** The new `gen_dict_pairs()` branch appears specifically designed to avoid transferring plain pair values into tagged dict slots without boxing. |
| Nested containers | Findings 1 and 2. |
| GC rooting | **No finding.** The added boxing calls create additional allocation points, but the implementation of union boxing, roots across runtime calls, and the collector is not supplied. I cannot establish a concrete unrooted interval from these hunks. |
| Unrelated containers sharing a widened type | Findings 1 and 3. |
| JSON and `repr` printing | **No finding.** The descriptor concern in findings 1 and 4 concerns conversion to dynamic storage, not evidence of an independent printing bug. |
| Potential v0.11.0 regressions | Findings 1 and 2 are the first baseline comparisons I would run. No regression is established without that comparison. |
| Admission take-back fix | **No finding** in the reset itself. Clearing `bsub` alongside `bsubn` is consistent with the newly introduced provisional cache entries. Finding 2 concerns a different cache lifetime. |

## Release recommendation

Run **1 and 2 first**, against both v0.11.0 and rc.2, preferably in JIT and AOT modes. They exercise the two most consequential representation boundaries introduced by this change: recursive dynamic descriptor construction and recursively computed builtin subclass layouts.

I would not hold the release solely for finding 3's admission limitation or finding 4 if it proves pre-existing. Conversely, any accepted program producing a wrong result, runtime descriptor failure outside the documented deviations, invalid IR, or a crash in findings 1 or 2 meets the stated major-bug threshold.