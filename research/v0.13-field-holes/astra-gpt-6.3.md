# Review: PR #2136

**Recommendation: request changes.** I would not merge this version without addressing the reentrant-fill and speculative-compilation issues below. In particular, the new code does not maintain the invariant that every store into a container agrees with the type used to allocate it.

The allocation-token approach is reasonable, and the ordinary, non-reentrant case looks considerably better than simply changing `ClassInfo.ftypes` after compiling `__init__`. However, there are several ways to bypass the assumptions behind that approach.

This is a static review of the supplied diff and function bodies. I have not executed the compiler. I distinguish defects visible in the implementation from proposed reproducers whose exact behavior depends on code not supplied, such as `typed_now`, `gen_coerce`, and the backend's container lowering.

## Summary

| ID | Severity | Finding | Confidence |
|---|---|---|---|
| 1 | **Blocker** | A nested fill can decide a field while an outer fill is compiling; the outer fill can then store an incompatible payload | Defect visible in code |
| 2 | **Blocker** | `dry()` can commit field types and allocation decisions from discarded expressions | Defect visible in code |
| 3 | High | Field lookahead can recursively invoke itself without a progress guard | High; depends on `typed_now` |
| 4 | High | Lookahead uses fills from branches that will not compile | Defect visible in code |
| 5 | High | A field allocation inside a function with a placeholder return may not receive its decided layout | Requires backend/settling verification |
| 6 | High | First-fill lowering omits representation conversions performed for local containers | Defect visible in code; reachability needs verification |
| 7 | Medium | Non-filling method calls bypass same-function lookahead | Defect visible in code |
| 8 | Medium | Field `extend` does not implement the inference supported by local `extend` | Defect visible in code |
| 9 | Medium | The new field refinement omits the existing narrowing-attempt restriction | Requires verification |
| 10 | Medium | Repeated receiver speculation risks exponential compilation work | Requires measurement |

**I did not establish a regression in a program that successfully compiles on main.** Most of the examples below use the newly supported field declarations, so main would reject them. That distinction matters under the stated compatibility rule.

---

# 1. Blocker: reentrant fills can violate the container's layout

**Locations:**

- `declarations.py:3904`, `gen_refine_field_hole`
- `declarations.py:3935`, `gen_field_hole_fill`
- `declarations.py:3973`, `gen_field_hole_store`

Consider:

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
b.xs.extend([2.5] if b.xs.append(1) is None else [3.5])
print(b.xs)
print(type(b.xs[1]).__name__)
```

CPython:

```text
[1, 2.5]
float
```

This should either compile with those semantics or be rejected as an incompatible fill.

The problem is the sequence in `gen_field_hole_fill`:

```python
o = self.expr(x, "")
...
v = self.expr(args[-1], "")
...
self.refine_field_hole(c, x.s, ...)
t = self.classes[c].ftypes[x.s]
```

The value expression can itself perform a fill of the same field.

On the outer `extend` path:

1. The receiver is read as `list[?]`.
2. Compiling the argument encounters `b.xs.append(1)`.
3. That inner fill changes the field to `list[int]` and decides the allocation tokens accordingly.
4. The outer fill obtains a `list[float]` argument.
5. It calls `refine_field_hole(..., "list[float]")`.

But `gen_refine_field_hole` only updates fields **still containing `?`**:

```python
if "?" in d.ftypes.get(name, "") and ...:
    self.set_ftype(d, name, t)
```

It does not check whether the already-decided field agrees with the newly proposed type.

The outer `extend` then emits:

```python
self.rt("pys_list_extend", "void", [
    f"ptr {o.v}", f"ptr {v.v}"
])
```

There is no compatibility check between the actual destination and source element types.

If the expression follows this lowering path without an earlier speculative pass deciding it, I expect either incorrectly interpreted float bits or another representation-dependent failure. In particular, the runtime call has no statically visible conversion from float items to int items.

### GC variant

```python
class Item:
    def __init__(self, n: int) -> None:
        self.n = n


class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
b.xs.extend(
    [Item(7)] if b.xs.append(1) is None else [Item(8)]
)
print(type(b.xs[1]).__name__)
```

CPython:

```text
Item
```

The dangerous outcome is a pointer inserted into a list allocated with the non-scanning `list[int]` layout. This is precisely the GC invariant identified in the repository rules.

Even if the program happens to print the expected output without GC stress, that does not establish safety.

### This is not limited to `extend`

`append` and `insert` have the same stale-receiver-type problem:

```python
v = self.list_hold(
    self.coerce(v, elem(t)) if nones else v,
    elem(t) if nones else v.t
)
```

For an ordinary initially empty list, `nones` is false, so the operation does not coerce the incoming value to the now-decided element type.

Likewise, for item assignment:

```python
kval = self.expr(t.kids[1], "")
self.refine_field_hole(...)
ft = self.classes[c].ftypes[x.s]
self.dict_store(o.v, self.to_slot(kval), ..., targs(ft))
```

The key expression can cause a nested decision.

A second reproducer worth running is:

```python
class Box:
    def __init__(self) -> None:
        self.d = {}


def key(b):
    b.d["first"] = 1
    return 2


b = Box()
b.d[key(b)] = "second"
print(b.d)
```

CPython:

```text
{'first': 1, 2: 'second'}
```

If compiling the template `key` happens during evaluation of the key argument, the outer operation has both an incompatible key and an incompatible value. It must not store them using the inner fill's dictionary layout.

### Fix

Make refinement an operation on the **current canonical field state**, not a promise that the state is still unresolved.

At minimum:

- After compiling every argument, index or other potentially reentrant expression, fetch the current root field type again.
- If already decided, validate the pending operation using the ordinary typed-container store logic.
- If undecided, decide it once.
- Never pass incompatible element layouts to a raw `pys_list_extend`.
- Preserve CPython's receiver and argument evaluation order; do not fix this by evaluating the receiver twice.

I would strongly prefer sharing the final store-lowering code with the ordinary typed-container paths instead of maintaining a second implementation.

This is a merge blocker independent of whether the first proposed reproducer happens to be intercepted by an earlier dry traversal.

---

# 2. Blocker: speculative compilation can permanently decide a field

**Locations:**

- `variables.py:2057`, `gen_dry`
- `declarations.py:3830`, `gen_field_lookahead`
- `declarations.py:3872`, `gen_hole_field`
- `declarations.py:3904`, `gen_refine_field_hole`
- `emission.py:1159`, `gen_decide_hole`

`gen_dry` discards blocks and restores some path-related facts. It does **not** restore:

- `ClassInfo.ftypes`
- `fkk`
- `holes[k]`
- changes to allocation instructions made by `decide_hole`
- the corresponding reopening/settling decisions

The new refinement code has no `self.drying` restriction.

That means compiling a discarded expression can decide the type of an allocation in an entirely different, retained function.

A particularly concerning interaction is that the new lookahead itself calls `dry()` on receiver expressions and value expressions from arbitrary syntactic fill sites.

### Candidate reproducer

```python
class Box:
    def __init__(self) -> None:
        self.xs = []
        self.ys = []


def run(b, flag):
    for y in b.ys:
        print(y)

    if isinstance(flag, str):
        (b if b.xs.append(1) is None else b).ys.append(3)

    b.xs.append("ok")
    b.ys.append(4)


b = Box()
run(b, 0)
print(b.xs, b.ys)
```

CPython:

```text
['ok'] [4]
```

The selected template specialization should not compile the `str` branch.

However, `field_lookahead` searches that branch for a fill of `ys`, and does this:

```python
c = unopt(self.dry(x.kids[0]))
```

There is no `calls_open` check on the receiver expression. If `typed_now` admits that receiver, speculative compilation of it can decide `xs` as `list[int]`.

The actual `b.xs.append("ok")` would then be rejected or otherwise compiled against a decision made by code that does not run.

The exact reachability of this reproducer depends on `typed_now` and conditional-expression lowering. The underlying state leak does not: a field fill reached inside `dry()` uses the same mutating functions as a real fill.

### Diagnostics are also a concern

The new code has unconditional calls to `self.err`, including in:

- `gen_field`
- `gen_refine_field_hole`
- `gen_field_hole_fill`
- `gen_field_hole_store`

These paths are reachable from `dry()`.

The implementation of `self.err` was not supplied, so I cannot establish whether these become externally reported diagnostics. I would require an explicit test demonstrating that a failed speculative probe does not report a diagnostic for an expression that is never compiled for real.

### Fix

Define an explicit speculative-state contract.

There are two reasonable designs:

1. **Transactional speculative typing.** Roll back tentative field decisions and changes to retained allocations when dropping speculative code.
2. **Separate constraint discovery from commitment.** A dry traversal may obtain a candidate type, but only retained compilation may commit it.

The second approach is probably easier to reason about.

A complication is that a dry traversal may legitimately cause a nested function to be compiled and retained. Its decisions must stay consistent with its retained IR. Simply saving and restoring `ftypes` around `dry()` would therefore be insufficient.

The PR needs to distinguish definitions and IR that survive speculation from expression IR that does not.

---

# 3. High: unguarded recursive field lookahead

**Location:** `declarations.py:3830`, `gen_field_lookahead`

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []


def fill(b: Bag) -> None:
    for x in b.xs:
        print(x)
    b.xs.extend(b.xs)
    b.xs.append(1)


b = Bag()
fill(b)
print(b.xs)
```

CPython:

```text
[1]
```

The initial iteration needs the item type, so it invokes field lookahead. The first syntactic fill is:

```python
b.xs.extend(b.xs)
```

Lookahead attempts:

```python
vt = self.dry(v)
```

where `v` is `b.xs`, the very field whose type is being resolved.

Reading that field can invoke:

```python
self.field_lookahead(o.t, name)
```

again.

There is no active-lookahead guard, no exclusion of self-dependent fill values, and no progression to a subsequent candidate.

`gen_hole_early` has a `fieldbusy` guard, but that guard is installed **after** lookahead has already been attempted. It does not protect this recursion.

**Predicted Pystachy behavior:** recursion until a compiler recursion error, if `typed_now` accepts the attribute expression and its dry read takes the ordinary `gen_field` path. Otherwise, likely an inference rejection.

### Mutual dependency

Also test:

```python
class Pair:
    def __init__(self) -> None:
        self.a = []
        self.b = []

    def fill(self) -> None:
        for x in self.a:
            print(x)
        self.a.extend(self.b)
        self.b.extend(self.a)
        self.b.append(7)


p = Pair()
p.fill()
print(p.a, p.b)
```

CPython:

```text
[] [7]
```

Here the inference dependency is `a → b → a`.

### Fix

Install a guard keyed by the canonical root field **before** entering lookahead. Treat a recursive dependency as an unresolved candidate, not as an instruction to recursively ask the same question.

Preferably, collect constraints and solve them to a fixed point. At minimum, skip self-dependent candidates and continue looking for a concrete seed.

A clean rejection is preferable to compiler recursion.

---

# 4. High: syntactic lookahead uses fills from unselected branches

**Locations:**

- `declarations.py`, `attr_fill_sites`
- `declarations.py:3830`, `gen_field_lookahead`

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []


def fill(b, value):
    for x in b.xs:
        print(x)

    if isinstance(value, str):
        b.xs.append("unused")
    else:
        b.xs.append(42)


b = Bag()
fill(b, 1)
print(b.xs)
```

CPython:

```text
[42]
```

The documented template rule is:

> In a template, only code that runs for the selected argument types contributes to inference.

`attr_fill_sites` traverses every child of an `if`, including both branches. It has no specialization-dependent reachability check.

The lookahead therefore encounters:

```python
b.xs.append("unused")
```

first, sees a completely typeable receiver and literal, and decides `list[str]`.

When the actually selected branch is compiled, `b.xs.append(42)` is incompatible.

**Expected Pystachy behavior:** rejection equivalent to `expected str, got int`, assuming the template specialization performs the documented `isinstance` branch selection.

This is not merely a limitation concerning insufficient inference. It is a concrete mismatch between the declared inference rule and the candidate-selection algorithm.

Reversing the branches can change the result without changing what the selected specialization does.

### Comprehension scope is another instance of the same problem

`attr_fill_sites` descends into comprehension bodies without accounting for their bindings. For example:

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []


def fill(b: Bag, i: str) -> None:
    for x in b.xs:
        print(x)
    values = [b.xs.append(i) for i in range(3)]
    print(len(values))


b = Bag()
fill(b, "outer")
print(b.xs)
```

CPython:

```text
3
[0, 1, 2]
```

At the lookahead site, the name `i` can resolve to the outer `str` parameter. At the actual fill, it is the comprehension's integer iteration variable.

The surrounding comprehension may have independent support limitations, but the lookahead algorithm does not have the lexical environment needed to infer this fill reliably.

### Fix

Lookahead must respect:

- specialization-dependent branch selection;
- unreachable code after unconditional exits;
- comprehension and generator bindings;
- local rebinding between the read and the candidate;
- narrowing facts valid only at the candidate.

A conservative alternative is to decline lookahead through scopes or control-flow constructs whose environments cannot be reconstructed.

Do not permanently refine a field from a syntactic expression simply because it can be typed in the environment of an earlier read.

---

# 5. High: an allocation in a template with an open return may miss its layout decision

**Locations:**

- `declarations.py:3880`, `gen_field_empty`
- `emission.py:1159`, `gen_decide_hole`
- `variables.py:1896`, `gen_typed_empty`
- `emission.py:991`, `gen_settle_program`

This is a memory-layout concern that needs verification in the omitted settling and lowering code.

```python
class Box:
    def __init__(self) -> None:
        self.d = {}


def reset(b):
    b.d = {}
    return []


b = Box()
unused = reset(b)
b.d["ab"] = 7
key = "".join(["a", "b"])
print(len(unused), b.d.get(key, -1))
```

CPython:

```text
0 7
```

`reset` has two logically independent empty containers:

1. The dictionary stored in `b.d`.
2. The empty list returned to the caller.

The field allocation gets a token in `fkk`. If a subsequent fill resolves that token from another function, `gen_decide_hole` contains:

```python
if placeholder(fn.f.ret) and fn is not self.fn:
    return
```

The check is based on the **enclosing function's return type**, not whether the specific allocation is the returned empty container.

The comment justifies this for a template's empty return:

```python
# a template's empty result that it returns open:
# each call types it
```

That justification does not apply to an unrelated dictionary stored into a field.

`self.holes[k]` is updated before the return, so it is possible that another settling mechanism recovers the correct type. However, the usual actions of updating `i.t`, marking the temporary closed, and reopening the function are skipped.

**Predicted failure if settling does not recover it:** dictionary allocated with the wrong key kind, leading to a failed lookup or incorrect dictionary behavior.

### GC version

```python
class Item:
    def __init__(self, n: int) -> None:
        self.n = n


class Box:
    def __init__(self) -> None:
        self.items = []


def reset(b):
    b.items = []
    return {}


b = Box()
unused = reset(b)
b.items.append(Item(71))

for i in range(10000):
    temporary = Item(i)

print(b.items[0].n)
```

CPython:

```text
71
```

Run this under GC stress and inspect the allocation instruction **inside `reset`**, not just the field load and append in the caller.

### Fix

Record the provenance of each hole. A placeholder-return exception should apply to holes representing the function's open return, not every allocation in a function whose return happens to be open.

Alternatively, demonstrate with an IR assertion that the existing settling code independently resolves every field allocation in this situation.

---

# 6. High: first-fill lowering omits existing representation conversions

**Locations:**

- `declarations.py:3935`, `gen_field_hole_fill`
- `declarations.py:3973`, `gen_field_hole_store`
- Compare `variables.py:2095`, `gen_fill`
- Compare `variables.py:2660`, ordinary unresolved-list assignment

The local implementation explicitly handles `list[dyn]`:

```python
elif m != "extend" and self.qtype(name) == "list[dyn]":
    v = self.coerce(v, "dyn")
```

Its comment is significant:

```python
# an Any container's box, which a list of them holds: ctype
```

The new field implementation does not perform this conversion when the original receiver is an ordinary empty list:

```python
v = self.list_hold(
    self.coerce(v, elem(t)) if nones else v,
    elem(t) if nones else v.t
)
```

The item-assignment implementation has the same omission.

### Candidate reproducer

```python
from typing import Any


class Bag:
    def __init__(self) -> None:
        self.xs = []


def put(b: Bag, values: list[Any]) -> None:
    b.xs.append(values)


b = Bag()
values: list[Any] = [1, "two"]
put(b, values)
print(b.xs[0])
```

CPython:

```text
[1, 'two']
```

If `ctype("list", [v.t], True)` normalizes this to the `list[dyn]` representation described by the local implementation, the field path stores the container pointer rather than its required dynamic box.

That could be an invalid payload read, not merely a type-checking difference.

I cannot establish the exact normalization cases without `ctype`, `list_hold`, and `list_store`. The missing conversion relative to the corresponding existing implementation is nevertheless directly visible.

### Dictionary variant

```python
from typing import Any


class Box:
    def __init__(self) -> None:
        self.d = {}


def put(b: Box, values: list[Any]) -> None:
    b.d["key"] = values


b = Box()
values: list[Any] = [1, "two"]
put(b, values)
print(b.d["key"])
```

CPython:

```text
[1, 'two']
```

The existing local machinery also has explicit `dict[dyn,dyn]` key and value boxing paths. The new code relies on `to_slot(kval)` and passes the raw value to `dict_store`.

The relevant question is whether `dict_store` independently makes both conversions. If not, the field version has the analogous bug.

### Fix

Extract shared helpers for lowering the first store into a now-decided container. Those helpers should own:

- dynamic boxing;
- optional representation conversion;
- tuple holding and ownership;
- large-integer representation;
- dictionary key conversion;
- the ordinary store's compatibility checks.

The difference between a local and a field should be how its type and allocation tokens are resolved, not how its payload is encoded.

---

# 7. Medium: non-filling method calls miss same-function lookahead

**Locations:**

- `calls.py:254`, `gen_call`
- `declarations.py:4084`, `gen_field`

```python
class Counter:
    def __init__(self) -> None:
        self.d = {}

    def update(self) -> int:
        previous = self.d.get(1, 0)
        self.d[1] = 42
        return previous


c = Counter()
print(c.update(), c.update())
```

CPython:

```text
0 42
```

The regular field-read path does:

```python
self.field_lookahead(o.t, name)
if "?" in ci.ftypes[name]:
    self.hole_early(o.t, name)
```

But method-call dispatch does:

```python
if ... and f.s not in HOLE_FILLS:
    self.hole_early(...)

if ... and self.hole_field(...) != "":
    return self.field_hole_fill(...)
```

It never tries `field_lookahead`.

If `update` is currently being compiled and the only fill is later in `update`, `hole_early` ordinarily cannot usefully compile that same method again. The unresolved call is then routed to `field_hole_fill`, which rejects `.get()`.

**Predicted Pystachy behavior:** an inference error for `.get()`, despite the later literal-key/literal-value store being sufficient to infer the dictionary type.

A simpler list example:

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []

    def fill(self) -> None:
        self.xs.clear()
        self.xs.append(1)


b = Bag()
b.fill()
print(b.xs)
```

CPython:

```text
[1]
```

This is also order-dependent: compiling a different filling method first may make these operations work via ordinary typed method dispatch.

### Fix

Use one helper to resolve a field read that requires an item type. Both attribute reads and non-filling method calls should invoke it, in the same order:

1. Same-function safe lookahead.
2. Safe early compilation.
3. Diagnostic if unresolved.

Then dispatch the now-typed method normally.

---

# 8. Medium: field `extend` does not have local `extend` semantics

**Locations:**

- `declarations.py:3935`, `gen_field_hole_fill`
- Compare `variables.py:2095`, `gen_fill`

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
b.xs.extend((1, 2, 3))
print(b.xs)
```

CPython:

```text
[1, 2, 3]
```

The new implementation evaluates the argument using `expr` and explicitly rejects anything that is not already a list:

```python
if m == "extend" and not is_list(v.t):
    self.err(...)
```

Compare with the local path, which supports `consume`, `as_list`, map expressions, generator expressions, generator instances, and object iteration.

The same issue applies to:

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
b.xs.extend(i * i for i in range(4))
print(b.xs)
```

CPython:

```text
[0, 1, 4, 9]
```

**Predicted Pystachy behavior:** rejection of the tuple and generator-expression first fills, unless an earlier compilation happens to decide the field and routes these calls through the ordinary method path.

For example, an earlier `append(0)` can change whether a later `extend(range(...))` is supported, even though both supply integer items.

This contradicts the broad documentation that the field works the same way as a local.

### Fix

Reuse the local iterable-consumption machinery. Do not implement generator extension by materializing everything first: user code in `__iter__` or the generator can inspect or mutate the destination between yielded values.

For example:

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []


def values(b: Bag):
    yield 1
    print(len(b.xs))
    yield 2


b = Bag()
b.xs.extend(values(b))
print(b.xs)
```

CPython:

```text
1
[1, 2]
```

Any implementation that materializes the generator before extending will print `0` instead of `1`.

If iterable first fills are intentionally out of scope, narrow the documentation and add explicit rejection tests.

---

# 9. Medium: missing protection against speculative narrowing types

**Locations:**

- `declarations.py:3554`, existing `gen_refine_field`
- `declarations.py:3904`, new `gen_refine_field_hole`

The existing field-refinement path contains a very deliberate safeguard:

```python
if self.xtry.startswith("narrow:") and self.holds_union(t, []):
    self.err(f"field '{name}' would take a union that a narrowing made")
```

The comment explicitly includes a container holding the narrowed value:

> also as a container's items (`[x]`)

The new field-container refinement does not have this restriction.

### Candidate reproducer

```python
class Op:
    pass


class A(Op):
    pass


class B(Op):
    pass


class C(Op):
    pass


class Bag:
    def __init__(self) -> None:
        self.xs = []


def put(b: Bag, x: Op) -> None:
    if isinstance(x, (A, B)):
        b.xs.append(x)


b = Bag()
put(b, A())
put(b, B())
put(b, C())
print(len(b.xs))
print(type(b.xs[0]).__name__, type(b.xs[1]).__name__)
```

CPython:

```text
2
A B
```

The concern is that an attempted narrowing can commit a transient union type to a shared field and its allocations, even though the existing ordinary field logic specifically disallows that escape.

The new backout test does not exercise this case. It stores `op.tag`, a common `str`, rather than `op`, the narrowed object.

**Predicted Pystachy behavior:** potentially commits the narrowing-created union rather than declining that particular compilation attempt. Whether this causes wrong IR, a later diagnostic, or is handled elsewhere depends on the narrowing machinery.

### Fix

Apply the equivalent narrowing-attempt check to the candidate container type before committing it, or document and test why the invariant no longer applies to this path.

---

# 10. Medium: repeated speculative receiver traversal can multiply work

**Locations:**

- `calls.py:254`
- `declarations.py:3872`, `gen_hole_field`
- `declarations.py:3935`, `gen_field_hole_fill`
- `statements.py:819`
- `variables.py:2660`

`hole_field` is not a cheap predicate:

```python
c = unopt(self.dry(x.kids[0]))
```

For a filling call, the code can execute it:

1. In the first `gen_call` condition, before checking `f.s not in HOLE_FILLS`.
2. In the second condition.
3. Again at the beginning of `gen_field_hole_fill`.
4. Then compile the receiver for real.

For non-filling calls, there can be another invocation to obtain the argument to `hole_early`.

Also, `fholes` is indexed by unqualified field name and is never cleared. Thus a receiver is speculatively compiled even after its field has been decided, and potentially for unrelated classes that happen to use the same name.

### Benchmark

```python
class Node:
    def __init__(self) -> None:
        self.children = []


n = Node()
n.children.append(n)

print(
    len(
        n.children.copy()[0]
        .children.copy()[0]
        .children.copy()[0]
        .children.copy()[0]
        .children.copy()[0]
        .children
    )
)
```

CPython:

```text
1
```

Generate equivalent sources at depths 2, 4, 6, 8, 10, 12 and 16.

If `typed_now` admits these receivers and each nested dry invocation repeats the same dispatch logic, the recurrence is multiplicative, not linear.

I would measure `pdry`, total `gen_hole_field` invocations, compilation time, and maximum compiler recursion depth. The PR's existing depth-three backout test is not a substitute for this benchmark.

### Fix

- Compute `hole_field` once per dispatch decision.
- Pass the discovered class into `field_hole_fill`, `field_hole_store` and `field_empty`.
- Test `f.s not in HOLE_FILLS` before performing expensive receiver speculation where applicable.
- Prefer using a receiver `Val` obtained during ordinary expression compilation over repeated dry compilation of its AST.
- If caching speculative results, restrict their lifetime to an environment in which the relevant type and narrowing facts remain valid.

---

# Undo-log and restart audit

## What appears correct

The new `fkk` undo log is internally coherent for the normal `tried()` / `tried_back()` pair:

```python
len(self.fklog_key)
```

is appended at index 88, and `tried_back` restores it using:

```python
while len(self.fklog_key) > z[88]:
```

Both addition of allocation tokens and clearing them during refinement go through `set_fkk`.

The distinction between absence and a previous string value is preserved with `"\x00"`.

The ordinary scenario therefore appears covered:

1. A retained `__init__` creates an unresolved allocation.
2. A tentative function decides the field.
3. That function compilation is backed out.
4. The previous `fkk` token string is restored.
5. The existing field-type and hole undo mechanisms restore the other associated state.

This is the right shape of solution.

## What is not established

The PR introduces state whose validity is wider than a single function compilation, and the supplied code only demonstrates its rollback under `tried_back`.

| State | Expected lifetime | Review result |
|---|---|---|
| `fkk` | Surviving allocations of an unresolved root field | Logged for `tried_back`; not isolated by `dry()` |
| `fklog_key`, `fklog_old` | Transactions that may restore `fkk` | Normal paired rollback looks correct |
| `fholes` | Conservative discovery index | Monotonic; not rolled back |
| `ClassInfo.ftypes` | Current committed class-family type | Existing `ftlog` used, but dry decisions survive |
| `holes[k]`, allocation `Ins.t` | Must agree with every surviving allocation | Existing undo facilities present; complete restoration not demonstrated |
| `fn.build.closed` / reopened functions | Must reflect surviving hole decisions | Requires inspection of existing undo implementation |
| `fieldbusy` | Active inference recursion | Existing key removed only on normal return |
| `allowq` | Permission for a particular read | New uses overwrite rather than preserve prior state |

The supplied code does not include the full `Frame`, `save`, `restore`, function restart, and `Rejoin` implementations. I cannot verify that every path that discards code uses `tried_back` or creates an entirely fresh `Gen`.

**I would not claim that the undo log covers every discard path based on this diff.**

### Specific issue: `allowq` is not nest-safe

Both new first-fill functions contain:

```python
self.allowq = True
o = self.expr(x, "")
self.allowq = False
```

This differs in significance from the local helper's simple name read. A field receiver can involve another arbitrarily complex expression.

The new code can:

- permit unresolved reads in subexpressions other than the intended field;
- overwrite an outer `allowq=True` context with `False`;
- leave state inconsistent when a speculative attempt exits nonlocally, unless the outer machinery restores it.

The implementation should preserve the previous value and preferably scope the exemption to the final field access, not the receiver's entire expression tree.

### Specific issue: `fholes` is a permanent name-only index

This does not by itself prove a wrong result: `hole_field` subsequently checks the actual class and its current field type.

It can be safe to retain such an index across discarded speculation if it is strictly a conservative optimization hint. However, the lookup currently triggers `dry()` on the receiver, and `dry()` can have compiler-visible effects. Consequently, retaining the index is not demonstrably semantically inert.

The PR should state explicitly whether it is allowed to retain:

- candidate field names;
- allocation tokens from discarded IR;
- field-type decisions from dropped expressions;
- nested functions compiled during a dry traversal.

These are different categories of state and should not share an implicit policy.

---

# Additional adversarial cases I would require

These are **test recommendations, not additional confirmed defects**.

## A. An inherited field with incompatible fills through siblings

```python
class Base:
    def __init__(self) -> None:
        self.xs = []


class Left(Base):
    def put(self) -> None:
        self.xs.append(1)


class Right(Base):
    def put(self) -> None:
        self.xs.append("a")


a = Left()
b = Right()
a.put()
b.put()
print(a.xs, b.xs)
```

CPython:

```text
[1] ['a']
```

Given the PR's shared class-family layout rule, Pystachy should reject this unless it has an explicitly supported common representation.

Repeat with:

- reversed call order;
- reversed class declaration order;
- methods called through `Base`-typed arguments;
- a sibling that does not override anything;
- a subclass specialization created after the decision.

The visible `gen_refine_field_hole` loop propagates decisions to existing descendants. It does not prove that future descendants or specializations inherit the concrete type correctly.

## B. Reset before and after the decision

```python
class Item:
    def __init__(self, n: int) -> None:
        self.n = n


class Bag:
    def __init__(self) -> None:
        self.xs = []

    def reset(self) -> None:
        self.xs = []


b = Bag()
b.reset()
b.xs.append(Item(1))
old = b.xs
b.reset()
b.xs.append(Item(2))

for i in range(10000):
    temporary = Item(i)

print(old[0].n, b.xs[0].n)
```

CPython:

```text
1 2
```

The post-decision `self.xs = []` should fall through to ordinary contextually typed assignment because `hole_field` sees a concrete type. That looks correct in principle.

Verify that:

- allocations compiled before refinement are patched;
- allocations compiled after refinement are born concrete;
- retained aliases to previous allocations remain valid;
- all three allocation sites use a pointer-scanning layout.

## C. Aliases to an unresolved field

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []


b = Bag()
alias = b.xs
alias.append("hello")
print(b.xs)
```

CPython:

```text
['hello']
```

I expect the new implementation will generally reject this, because `attr_fill_sites` only recognizes direct attribute targets.

That is a reasonable conservative limitation if documented. What must not happen is independent inference for the alias and the field, with only one of them deciding the allocation.

Also test a real shared allocation between two fields:

```python
class Pair:
    def __init__(self) -> None:
        self.a = []
        self.b = []


p = Pair()
p.a = p.b = []
p.a.append(1)
p.b.append("x")
print(p.a, p.b)
```

CPython:

```text
[1, 'x'] [1, 'x']
```

The new `field_empty` path only handles `len(n.kids) == 2`, so chained assignment takes another path. The compiler must either track shared provenance or reject the unsupported case.

## D. Recursive filling functions

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []


def fill(b: Bag, n: int) -> None:
    if n > 0:
        fill(b, n - 1)
    b.xs.append(n)


b = Bag()
fill(b, 3)
print(b.xs)
```

CPython:

```text
[0, 1, 2, 3]
```

Then add a read before the recursive call. Verify that early compilation does not recursively re-enter a partially compiled function and that the field's layout remains stable across recursive call edges.

## E. Closure fills

```python
class Bag:
    def __init__(self) -> None:
        self.xs = []


def run(b: Bag) -> None:
    def put() -> None:
        b.xs.append("x")

    put()
    print(b.xs)


run(Bag())
```

CPython:

```text
['x']
```

`attr_fill_sites` explicitly skips nested definitions and lambdas. That is sound for its source-order search, but it means closure compilation must independently establish and retain the field decision.

Test both a closure compiled immediately and one that escapes and is invoked later.

## F. Mutations during hashing

```python
class Box:
    def __init__(self) -> None:
        self.d = {}


class Key:
    def __init__(self, b: Box) -> None:
        self.b = b

    def __hash__(self) -> int:
        self.b.d = {}
        return 1


b = Box()
k = Key(b)
b.d[k] = 7
print(len(b.d))
```

CPython:

```text
0
```

The dictionary being written is the old dictionary, while the field points to a new one after `__hash__` runs.

`gen_field_hole_store` obtains the receiver before invoking `dict_store`, which is the right starting point. But this test also checks that the old receiver is rooted and that any cached field/path facts are invalidated by user code executed in the store.

If user-defined hashable keys are unsupported for this subset, use the corresponding supported key-hook case or require a clean rejection.

---

# Compatibility with main

I would separate compatibility testing into two categories.

### Newly accepted programs

Programs with a genuinely uninferrable empty field in a main-module class were rejected by main. A newly introduced inference rejection for such a program is not, by itself, a compatibility regression.

Most findings above are about the safety and consistency of newly accepted programs.

### Previously accepted programs

The main regression risk is the unqualified `fholes` index and the extra speculative traversal it introduces, especially when a hole-bearing specialization is transient or when multiple classes share attribute names.

A useful control is:

```python
class Existing:
    def __init__(self) -> None:
        self.items: list[int] = []


def get(e: Existing) -> Existing:
    print("get")
    return e


e = Existing()
get(e).items.append(1)
print(e.items)
```

CPython:

```text
get
[1]
```

Check this in contexts where some other class or discarded specialization has registered `"items"` in `fholes`.

The expected runtime behavior must remain identical. Also check that the extra dry receiver traversal does not introduce a new compiler diagnostic for a previously valid expression.

The reported `irsame` result is good evidence for the existing corpus. It is not evidence that speculative state retention, mixed-layout aliasing or reentrant fills are safe.

---

# What I would change before approving

I would make the following requirements for the next revision:

1. **Make field decisions single-assignment and reentrancy-safe.** A second attempted decision must validate against the current type, never silently do nothing.
2. **Separate speculative inference from committed allocation decisions.** Explicitly document and test which effects of `dry()` may survive.
3. **Share first-store lowering with the existing local implementation.** In particular, reuse representation conversions, ownership, and iterable consumption.
4. **Make lookahead guarded and specialization-aware.** Do not infer from dead branches or from expressions in the wrong lexical environment.
5. **Audit allocation provenance.** Ensure every surviving allocation token is resolved even when its enclosing function has an unrelated placeholder return.
6. **Audit all restart paths.** Include `Frame`, save/restore, narrowing attempts, template recompilation, `Rejoin`, and any driver-level program reconstruction.
7. **Add layout assertions and adversarial tests.** Inspect the allocation in the producing function, not merely the type at the consuming field load. Run pointer-valued cases under GC stress in both JIT and AOT.
8. **Measure increasing nesting depth.** The new repeated receiver speculation warrants a dedicated compilation-complexity test.

The central issue is that **a field's type is a shared representation decision, not a local inference convenience**. Once it has determined an allocation's scanning policy, every compiled function, speculative attempt, inherited access, alias and later store must agree with that decision. The current implementation does not yet enforce that invariant at all of its entry points.