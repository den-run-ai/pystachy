## Review verdict

**I would hold the PR for another targeted probe run.** The fixes address the original nested-fill failures in the actual store path, but there are still ways for look-ahead to decide a field from the wrong fill. There is also a potentially substantial compilation-time regression in the new method-call dispatch.

The most interesting remaining issue is that **the fix for nested fills operates after operand compilation, whereas look-ahead can commit the outer fill's type before operand compilation even begins.**

I reviewed the supplied diff at `0fcd9346d`. I do not have an executable Pystachy checkout here, so the findings below distinguish defects demonstrable by source inspection from predicted runtime/compiler failures that need probes. The CPython outputs are derived from Python 3.13 semantics, not claimed execution results.

### Summary

| ID | Priority | Finding | Evidence |
|---|---|---|---|
| b01 | High | Look-ahead ignores an `insert` index that fills the field | Source-confirmed |
| b02 | High | Comprehension barrier can be bypassed by the comprehension's receiver | Source-confirmed |
| b03 | High | `dry()` can still commit a decision through a field **read** | Source-confirmed path; persistence needs testing |
| b04 | High | Potential exponential compilation of chained method calls | Source-confirmed repeated work; complexity needs testing |
| b05 | Medium | Unreachable fills after compound control flow can decide a field | Source-confirmed |
| b06 | Medium | Self-extend detection also skips unrelated classes' fields | Source-confirmed |
| b07 | Medium | Speculative compilation gives arbitrary unresolved-field methods the type `None` | Source-confirmed |
| b08–b13 | High if reproduced | Rebinding, callbacks, specialization, inheritance, rollback and GC hazards | Adversarial probes |

None of the source-confirmed gaps alone proves a new memory-corruption failure. In particular, a clean rejection of a previously unsupported program is acceptable under your ground rule.

---

## 1. Source-confirmed defects in look-ahead

### b01 — A preceding read defeats the nested-fill fix for `insert`

**Location:** `declarations.py`, `attr_fill_sites`, `gen_field_lookahead` around lines 3880–3935, and `gen_field_hole_fill` around 4000–4024.

```python
class B:
    def __init__(self):
        self.xs = []

    def run(self):
        print(self.xs)
        self.xs.insert(
            0 if self.xs.append(9007199254740993) is None else 1,
            2.5,
        )
        print(int(self.xs[1]))

B().run()
```

CPython 3.13:

```text
[]
9007199254740993
```

`9007199254740993` is deliberate: it fits in a signed 64-bit integer but is not exactly representable as a double.

The problem is the combination of:

```python
out.append(n)
out.append(n.kids[-1])
```

and:

```python
vt = self.dry(v)
```

For `insert`, `v` is the inserted **value**, not the index. Look-ahead processes the outer call first, sees `2.5`, and can commit `list[float]` without inspecting the index expression at all.

The actual fill implementation correctly evaluates the index first:

```python
i = self.ival(args[0], "", False)
v = self.expr(args[-1], "")
```

But if look-ahead has already decided the field, the call no longer goes through `gen_field_hole_fill`.

**Expected failure to probe:** if ordinary list append allows integer-to-float coercion, the last line prints:

```text
9007199254740992
```

A clean type rejection is safe. The source-level defect is the premature decision, not a demonstrated lossy coercion.

Run the same test with the first `print(self.xs)` removed. The two versions should not disagree on the representation of the integer.

**Suggested fix:** treat an `insert` index as an operand relevant to look-ahead. Conservatively stop at an index that can fill the field or invoke code that does. More generally, preserve operand evaluation order when determining whether an outer fill is safe to use as evidence.

---

### b02 — The comprehension sentinel is checked too late

**Location:** `declarations.py`, `attr_fill_sites` and `gen_field_lookahead`, especially:

```python
if not self.typed_now(x.kids[0]):
    continue
...
if v.kind == "lambda":
    return
```

```python
class B:
    def __init__(self):
        self.xs = []

    def run(self):
        print(self.xs)
        effects = [
            other.xs.append(9007199254740993)
            for other in [self]
        ]
        self.xs.append(2.5)
        print(int(self.xs[0]))

B().run()
```

CPython 3.13:

```text
[]
9007199254740993
```

The fix for a08 replaces the comprehension's item expression with a synthetic lambda. However, it does **not** similarly mark the receiver as belonging to the comprehension's scope.

At the preceding `print`, `other` is not yet typed in the enclosing function. Consequently, look-ahead can `continue` past the comprehension's fill rather than stop at its lambda sentinel. It then finds the later `append(2.5)`.

There is an even more adversarial variant using shadowing:

```python
class Other:
    def __init__(self):
        self.xs = [0]

class B:
    def __init__(self):
        self.xs = []

    def run(self):
        other = Other()
        print(self.xs)
        effects = [
            other.xs.append(9007199254740993)
            for other in [self]
        ]
        self.xs.append(2.5)
        print(int(self.xs[0]))

B().run()
```

The CPython output is identical. Here the outer `other` has the wrong class, so the root-class check can discard the site before reaching the sentinel.

**Expected failure:** premature `list[float]` selection, potentially producing `9007199254740992`, or a rejection. Only the former violates your acceptance rule.

**Suggested fix:** represent a scope barrier explicitly. Do not type a comprehension-bound receiver using the enclosing environment. A conservative barrier before `typed_now` would be safe, although it could unnecessarily block look-ahead for unrelated classes sharing a field name.

Also probe set/dict comprehensions and generator expressions if they have distinct AST kinds. The new propagation is explicitly:

```python
comp or n.kind == "listcomp"
```

Whether that covers those other constructs depends on the parser's normalization.

---

### b03 — The `dry()` fix does not cover speculative field reads

**Location:** `declarations.py`, `gen_field` around 4152–4166, `gen_field_lookahead`, `gen_hole_early`, and `gen_refine_field_hole`.

```python
class B:
    def __init__(self):
        self.xs = []
        self.ys = []

def put(b, value):
    b.ys.append(value)

def run(b: B):
    print(b.xs)
    put(b, 9007199254740993)
    b.ys.append(2.5)
    b.xs.append(b.ys[0])
    print(int(b.ys[0]))

run(B())
```

CPython 3.13:

```text
[]
9007199254740993
```

The intended adversarial compilation sequence is:

1. Reading `b.xs` starts look-ahead for `xs`.
2. It finds `b.xs.append(b.ys[0])`.
3. It calls `self.dry` on `b.ys[0]`.
4. That speculative read encounters the unresolved `ys`.
5. `gen_field` starts look-ahead for `ys`.
6. The first syntactically visible `ys` fill is `b.ys.append(2.5)`. The preceding generic `put` hides the actual earlier fill.
7. `gen_refine_field_hole` can commit `ys` as `list[float]`.

The new guard:

```python
if self.drying > 0:
    return Val("null", "None")
```

is in `gen_field_hole_fill`. It does not guard this alternative path:

```text
dry
  -> gen_field
     -> gen_field_lookahead
        -> gen_refine_field_hole
```

Nor does `gen_field` guard the fallback through `gen_hole_early`.

**Expected failure:** a speculative decision visible to the actual specialization of `put`, potentially causing a precision loss or an order-dependent rejection.

**What remains unconfirmed:** whether `dry()` independently restores all such mutations, whether `calls_open` prevents this particular operand from being examined, and whether the specialization is compiled earlier for another reason.

This is the first probe I would run with instrumentation. Log every invocation of `gen_refine_field_hole` with:

```text
root.field, previous type, new type, drying, curfn, line
```

A refinement occurring while `drying > 0` is not automatically wrong, but one surviving an abandoned speculative operation needs a clear justification.

---

### b04 — New repeated receiver compilation may be exponential

**Location:** `calls.py:257–262`, `declarations.py:gen_hole_field`.

The new dispatch does this:

```python
if f.kids[0].kind == "attr" and self.hole_field(f.kids[0]) != "" and f.s not in HOLE_FILLS:
    ...
if f.kids[0].kind == "attr" and self.hole_field(f.kids[0]) != "":
    ...
```

And `hole_field` does:

```python
if x.kind != "attr" or x.s not in self.fholes or not self.typed_now(x.kids[0]):
    return ""
c = unopt(self.dry(x.kids[0]))
```

Importantly, `self.fholes` is indexed by **field name**, and entries are not removed when a field is decided.

Try:

```python
class B:
    def __init__(self):
        self.xs = []

b = B()
for i in range(20):
    b.xs.append(b)

print(
    b.xs.pop().xs.pop().xs.pop().xs.pop()
     .xs.pop().xs.pop().xs.pop().xs.pop()
     .xs.pop().xs.pop().xs.pop().xs.pop()
     .xs.pop().xs.pop().xs.pop().xs.pop()
     .xs.pop().xs.pop().xs.pop().xs.pop()
    is b
)
```

CPython 3.13:

```text
True
```

At each `.pop()`, the two conditions can both dry-compile the entire prefix expression even though `xs` is already concrete. Ordinary compilation then needs that prefix again.

Without memoization or a suitably restrictive `typed_now`, this has a recurrence resembling:

```text
T(n) >= 2 T(n-1) + ordinary receiver compilation
```

**Expected failure:** very slow compilation, timeout, or compiler resource exhaustion as the chain grows.

This is especially worth testing because the effect could extend to completely unrelated classes with a concrete field named `xs`.

Generate chain lengths 4, 8, 12, 16 and 20, and count `gen_hole_field` and `dry` calls rather than relying only on wall-clock measurements.

**Suggested fix:** avoid the duplicate `hole_field` call when no hole exists, and introduce a cheap test for whether any unresolved field of that name remains. Ideally, avoid whole-expression dry compilation merely to dispatch a method whose receiver will immediately be compiled normally.

The duplicate work is present in the diff; exponential behavior is not established without inspecting `dry` and `typed_now`.

---

### b05 — `gen_field_fills` loses termination information from compound statements

**Location:** `declarations.py:gen_field_fills`, around lines 3810–3833.

```python
class B:
    def __init__(self):
        self.xs = []

def put(b, x):
    b.xs.append(x)

def run(b: B):
    print(b.xs)
    try:
        put(b, 9007199254740993)
        return
    finally:
        print(int(b.xs[0]))

    b.xs.append(2.5)

run(B())
```

CPython 3.13:

```text
[]
9007199254740993
```

The trailing append is unreachable.

`gen_field_fills` propagates a terminating result from a statically decided `if`, but for the generic compound-statement case it discards the recursive result:

```python
if kid.kind == "block":
    self.field_fills(kid.kids, name, out)
```

The `try` body returns, the `finally` runs, and control cannot reach the trailing append. Nevertheless, that append can appear in the candidate sites.

There is a simpler variant without exception handling:

```python
class B:
    def __init__(self):
        self.xs = []

def put(b, x):
    b.xs.append(x)

def run(b: B, flag: bool):
    print(b.xs)
    if flag:
        put(b, 9007199254740993)
        return
    else:
        put(b, 9007199254740993)
        return

    b.xs.append(2.5)

b = B()
run(b, True)
print(int(b.xs[0]))
```

Same CPython output.

**Expected failure:** unreachable code determines the type, potentially followed by lossy conversion. It is also possible that earlier AST simplification removes the unreachable statement, or the compiler safely rejects the program.

The bug is not that every terminating child block should terminate its parent — that would be wrong for loops and conditionals. The problem is that this walker is implementing a partial, divergent control-flow analysis.

**Suggested fix:** reuse the compiler's existing reachability analysis, or conservatively stop inferring across compound control flow whose continuation cannot be established.

---

### b06 — The self-extend skip is a same-spelling test, not a same-field test

**Location:** `declarations.py:gen_field_lookahead`, around 3900.

```python
if s.kind == "call" and s.kids[0].s == "extend" and v.kind == "attr" and v.s == name:
    continue
```

```python
class Source:
    def __init__(self):
        self.xs = [9007199254740993]

class B:
    def __init__(self):
        self.xs = []

    def run(self, source: Source):
        print(self.xs)
        self.xs.extend(source.xs)
        self.xs.append(2.5)
        print(int(self.xs[0]))

B().run(Source())
```

CPython 3.13:

```text
[]
9007199254740993
```

`source.xs` is a concrete `list[int]`, belonging to an unrelated class. It is valid evidence for the type of `B.xs`.

The skip ignores it solely because it has the same attribute spelling. Look-ahead can proceed to the float append instead.

**Expected failure:** a misleading rejection of the extend, or incorrect numeric conversion if the ordinary extend path permits coercion.

A simpler inference-quality probe is:

```python
class Source:
    def __init__(self):
        self.xs = [42]

class B:
    def __init__(self):
        self.xs = []

    def run(self, source: Source):
        print(self.xs)
        self.xs.extend(source.xs)
        print(self.xs)

B().run(Source())
```

CPython:

```text
[]
[42]
```

A rejection of this simpler example is not a ground-rule violation if the baseline rejects it too. It demonstrates lost inference capability.

**Suggested fix:** skip only a source proven to refer to the same unresolved field root, or let the re-entry guard handle cycles. An unrelated concrete source must remain usable evidence.

---

### b07 — `dry()` returns `None` for methods that do not return `None`

**Location:** `calls.py:257–262` and `declarations.py:gen_field_hole_fill`.

The guard added for a04 is broader than its comment:

```python
if self.drying > 0:
    return Val("null", "None")
```

The dispatcher can route **any** method on an unresolved field into this function if `hole_early` fails to decide the field. That includes `copy`, `pop`, `count`, `get`, etc.

```python
class B:
    def __init__(self):
        self.xs = []

    def run(self):
        if isinstance(self.xs.copy(), list):
            self.xs.append(1)
        else:
            self.xs.append(2)
        print(self.xs)

B().run()
```

CPython 3.13:

```text
[1]
```

**Expected failure to probe:** if speculative typing of the condition consumes the fabricated `None` and folds the branch without compiling the real call, the result could be `[2]`.

An even stronger effect-preservation test:

```python
class B:
    def __init__(self):
        self.xs = []

    def run(self):
        try:
            if isinstance(self.xs.pop(), int):
                print("int")
            else:
                print("other")
        except IndexError:
            print("empty")
        self.xs.append(1)

B().run()
```

CPython:

```text
empty
```

A clean rejection of either test is consistent with the documented limitation on methods before the first fill. Silently skipping `.pop()` is not.

**Suggested fix:** the dry shortcut should apply only to correctly shaped, known-`None` mutators. An unresolved method result should remain unknown or produce the ordinary inference diagnostic, rather than become `None`.

---

## 2. Runtime and representation hazards requiring probes

These are not demonstrated defects in the provided source. They are the cases I would add to the adversarial suite because they exercise invariants that the previous 40 shapes may not cover.

### b08 — Rebinding the field during an append argument

**Location:** `gen_field_hole_fill`, particularly the lifetime of `o.v` across `self.expr(args[-1], "")`.

```python
class B:
    def __init__(self):
        self.xs = []

def reset(b):
    b.xs.append(1)
    b.xs = []
    b.xs.append(2)
    return 3

b = B()
b.xs.append(reset(b))
print(b.xs)
```

CPython 3.13:

```text
[2]
```

Python captures the original list before evaluating `reset(b)`. The outer append must operate on that old list, not the replacement.

The diff actually looks correct in this respect:

```python
o = self.expr(x, "")
...
t = self.classes[c].ftypes[x.s]
...
self.list_store(Val(o.v, t), ...)
```

It rereads the **static field type**, not the runtime field value.

However, the original list may now be reachable only through the compiler temporary `o.v`.

**Failure signatures:**

- `[2, 3]`: receiver reloaded incorrectly.
- GC-stress crash: detached original container was not rooted across the callback.
- Ordinary compile-time rejection: permitted.

I would force allocation pressure in `reset` immediately after `b.xs = []`.

Also test receiver rebinding with a named expression if supported:

```python
class B:
    def __init__(self):
        self.xs = []

a = B()
b = B()
receiver = a
receiver.xs.append(7 if (receiver := b) is b else 8)
print(a.xs)
print(b.xs)
```

CPython:

```text
[7]
[]
```

The compiler must not reconstruct the receiver from the rebound local.

---

### b09 — `__hash__` replaces the dictionary during its first store

**Location:** `gen_field_hole_store`, `gen_refine_field_hole`, `key_kind`, `dict_store`, and the runtime dictionary insertion implementation.

```python
class B:
    def __init__(self):
        self.d = {}

class Key:
    def __init__(self, b: B):
        self.b = b

    def __hash__(self) -> int:
        self.b.d = {}
        return 17

b = B()
b.d[Key(b)] = 42
print(len(b.d))
```

CPython 3.13:

```text
0
```

CPython captures the original dictionary before hashing the key. The insertion completes into the original dictionary, which is no longer `b.d`.

This is a stronger lifetime test than an ordinary key expression because the callback occurs inside the dictionary insertion operation itself.

**Failure signatures:**

- `1`: insertion incorrectly retargeted to the replacement dictionary.
- GC-stress crash: old dictionary, key, or insertion state not rooted.
- Wrong-layout access if an incompatible replacement was accepted.

For the equality variant, use two colliding keys and rebind the dictionary from the stored key's `__eq__`:

```python
class B:
    def __init__(self):
        self.d = {}

class Key:
    def __init__(self, b: B):
        self.b = b

    def __hash__(self) -> int:
        return 17

    def __eq__(self, other) -> bool:
        self.b.d = {}
        return False

b = B()
b.d[Key(b)] = 1
b.d[Key(b)] = 2
print(len(b.d))
```

CPython:

```text
0
```

The second store exercises the normal, already-decided dictionary path.

For `extend(__iter__)`, the hole-fill path explicitly rejects non-list arguments, so a custom iterable should not itself reach the new raw `pys_list_extend` call unless the compiler treats it as a list. I would test list subclasses separately if supported.

---

### b10 — Specialization order and numeric key collisions

**Location:** `gen_refine_field_hole`, `gen_hole_early`, ordinary dictionary stores following refinement, and template specialization machinery.

```python
class B:
    def __init__(self):
        self.d = {}

def put(b, key, value):
    b.d[key] = value

a = B()
b = B()

put(a, 1.5, 10)
put(b, 9007199254740992, 20)
put(b, 9007199254740993, 30)

print(len(a.d))
print(len(b.d))
```

CPython 3.13:

```text
1
2
```

This tests something more consequential than an integer printing with a decimal point.

If specialization on `float` decides a class-wide `dict[float,int]`, and a later integer-key specialization converts each integer to double, the two distinct integer keys may collapse to one.

**Expected unsafe result:**

```text
1
1
```

A clean rejection is appropriate if the compiler cannot preserve the key semantics.

Run permutations:

- Integer-specialized `put` compiled first.
- Float-specialized `put` compiled first.
- Two named methods instead of a generic function.
- A subclass method supplying the first float.
- A method on an unrelated class accepting `other: B`.

The list analogue is worth keeping, but dictionary cardinality is a particularly strong observable because it detects semantic corruption even where ordinary numeric comparisons conceal representation changes.

---

### b11 — Conflicting container kinds and optional layouts across a class family

**Location:** `gen_scan_fields`, `gen_field_empty`, and:

```python
for d in self.classes.values():
    if "?" in d.ftypes.get(name, "") and (
        d is root or self.derives(d.name, root.name)
    ):
        self.set_ftype(d, name, t)
```

The propagation checks for an unresolved type, but does not locally check that the original container kind matches `t`.

```python
class Base:
    def __init__(self):
        self.xs = []

class Derived(Base):
    def __init__(self):
        self.xs = {}

a = Base()
b = Derived()
a.xs.append(1)
print(a.xs)
print(b.xs)
```

CPython 3.13:

```text
[1]
{}
```

**Expected failure if earlier field validation does not reject it:** treating the dictionary allocation as a list, printing the wrong empty container, or a runtime layout error.

The earlier class-scanning implementation may already reject this. It is not shown sufficiently to establish reachability.

A potentially more subtle variant keeps the same container kind:

```python
class Base:
    def __init__(self):
        self.xs = []

class Derived(Base):
    def __init__(self):
        self.xs = [None]

a = Base()
b = Derived()
a.xs.append(7)
print(b.xs[0] is None)
```

CPython:

```text
True
```

Here both fields are lists, but one needs an optional representation. The refinement code determines optionality from:

```python
cur = ci.ftypes[name]
if NONE_ITEM in cur:
    ...
```

It does not independently reconcile optionality for every class being updated.

Also run the same-class reassignment version:

```python
class B:
    def __init__(self):
        self.xs = []

b = B()
b.xs = [None]
b.xs.append(7)
print(b.xs[0] is None)
```

CPython:

```text
True
```

All three programs should either preserve their semantics or be rejected. The dangerous outcome is an accepted program whose allocation retains a different layout from the propagated class-wide type.

---

### b12 — Backout restores field metadata, but does it restore allocation decisions?

**Location:** `dynamic.py:gen_tried_back`, `declarations.py:gen_set_fkk`, `gen_refine_field_hole`, and `gen.py`'s `holes`/hole-operation state.

The new `fklog` transaction log is a good addition. I checked the supplied index arithmetic: `z[88]` is consistent with the newly appended count.

The unresolved question is this operation:

```python
for h in toks.split():
    self.decide_hole(int(h), t)
```

The diff shows restoration of:

- `ci.ftypes`
- `self.fkk`

It does not show restoration of the effects of `decide_hole` on an allocation operation that existed **before** the speculative checkpoint.

The relevant comment in `gen.py` describes some hole state as only growing. That makes this worth testing, but it is not enough to prove the bug.

A useful source-level seed is:

```python
class Item:
    def __init__(self, n: int):
        self.n = n

class B:
    def __init__(self):
        self.xs = []

def fill(b: B, flag: bool):
    value = None
    if flag:
        value = Item(37)
    b.xs.append(value)

b = B()
fill(b, True)
fill(b, False)
print(b.xs[0].n)
print(b.xs[1] is None)
```

CPython 3.13:

```text
37
True
```

This is a candidate for optional-type joining; it is not guaranteed to force `Rejoin`.

I would additionally implement a compiler-level test that deterministically performs:

```text
allocate field hole H
checkpoint
refine H to list[int]
back out
refine H to list[Item]
emit final allocation
```

Then assert that the final emitted allocation and GC descriptor are those of `list[Item]`.

Repeat in the opposite direction, and for `dict[str,Item]` versus `dict[str,int]`.

**Expected failure if rollback is incomplete:** stale scanner selection, an internal assertion on deciding a hole twice, or discarded compilation determining the final representation.

Another related concern is that the new `fieldbusy` guards are managed with manual `del` operations rather than exception-safe cleanup. Check whether `Rejoin` can escape any of those regions without resetting `fieldbusy`.

---

### b13 — Nested pointer retention and optional-list GC

**Location:** `gen_field_empty`, `gen_refine_field_hole`, `decide_hole`, `ctype`, `dict_store`, and list allocation/scanning code.

The most important GC test is not merely appending an object and reading it back. The object must become unreachable through every other path, and the nested container itself should have no independent root.

```python
class Item:
    def __init__(self, n: int):
        self.n = n

class B:
    def __init__(self):
        self.by = {}
        self.refs = [None]

def fill(b: B):
    b.by["key"] = [Item(123)]
    b.refs[0] = Item(456)

def churn():
    for i in range(10000):
        temporary = [Item(i)]

b = B()
fill(b)
churn()
print(b.by["key"][0].n)
print(b.refs[0].n)
```

CPython 3.13:

```text
123
456
```

Run with GC stress, ensuring allocations in `churn` are not optimized away and that collections occur after `fill` returns.

This exercises two distinct allocation paths:

1. `dict[str,list[Item]]` via a registered `fkk` hole.
2. `list[Item | None]` via `none_container`, which does not register an `fkk` token in the shown `gen_field_empty` implementation.

The second path deserves special attention because it may rely on an already pointer-capable representation for lists of `None`.

Also run the structurally simpler nested-container case:

```python
class B:
    def __init__(self):
        self.by = {}

def fill(b: B):
    b.by["key"] = [17, 23]

b = B()
fill(b)

for i in range(10000):
    temporary = [i]

print(b.by["key"][1])
```

CPython:

```text
23
```

Even though the leaf items are integers, the outer dictionary must scan its **list pointer**. A scanner selected using the leaf type rather than the immediate stored value type would be wrong.

For supported union types, repeat with an explicitly typed function argument so inference sees the union on the first fill, not merely two incompatible concrete specializations.

**Failure signatures:** stress-only crashes, stale object values, nested collections becoming corrupted, or behavior differing between JIT and AOT.

I cannot establish incorrect scanner generation from the provided diff because the implementation of `decide_hole` and the GC descriptors is not included.

---

## 3. Other requested areas

### Reads before the first fill

I would include this as a positive control, particularly because it combines an empty read, a backedge read, a later mutation and an exceptional exit:

```python
class B:
    def __init__(self):
        self.xs = []

    def run(self):
        try:
            for i in range(3):
                print(len(self.xs), bool(self.xs))
                for x in self.xs:
                    print(x)
                self.xs.append(i)
                if i == 1:
                    return
        finally:
            print(self.xs)

B().run()
```

CPython 3.13:

```text
0 False
1 True
0
[0, 1]
```

The critical property is that allowing an unresolved field for `len` or truth testing must not make later reads of its elements use an unresolved layout.

The new code consults the global `self.allowq` flag. I would particularly test compound receiver expressions under `len` and truth testing to ensure that permission is not accidentally inherited by a nested operation that does require the element representation.

I do not see a demonstrated failure here.

### Class attributes, `del`, `setattr`, slots and descriptors

The diff does not expose enough of attribute resolution, deletion and reflective stores to establish that they bypass field typing.

The minimum mutation matrix I would test is:

| Mutation after initial integer fill | Required behavior |
|---|---|
| `b.xs = [2.5]` | Preserve float semantics or reject |
| `setattr(b, "xs", [2.5])` | Same |
| `del b.xs` followed by a read | Raise `AttributeError`, resolve a class fallback if applicable, or reject |
| Property getter returning a different list | Mutate the returned list exactly once or reject |
| Inherited field with `__slots__` | Use the correct physical field offset and scanner |
| `other.xs.append(...)` | Respect the shared field type without changing the identity of either list |

I would not report these as bugs without seeing the existing attribute machinery.

### Generators and recursion

The per-root `fieldbusy` guards look directionally correct for a05/a06. The remaining risk is not an obvious direct recursive call in the supplied code, but interaction with recursive specialization, speculative function compilation, and abandoned compilation.

A useful generator control is:

```python
class B:
    def __init__(self):
        self.xs = []

    def values(self):
        yield len(self.xs)
        self.xs.append(7)
        yield self.xs[0]

b = B()
it = b.values()
print(len(b.xs))
print(next(it))
print(len(b.xs))
print(next(it))
print(b.xs)
```

CPython:

```text
0
0
0
7
[7]
```

Compile-time inference may inspect the generator body. Runtime execution must remain lazy, and the container must retain the correct representation across suspension.

---

## 4. Recommended changes before merge

### A. Make look-ahead conservative about evaluation order

The current walker is effectively a preorder AST search, not a search for the first operation that can establish the field's representation.

At a minimum:

- Consider both operands of `insert`.
- Consider assignment RHS, receiver and key in Python evaluation order.
- Treat comprehension-local receivers as scope barriers.
- Distinguish same-named fields belonging to different class roots.
- Do not cross uncertain control-flow termination to find a more convenient fill.

Returning “cannot infer” is preferable to choosing a type from an operand or statement that cannot establish it.

### B. Establish a single speculative-inference invariant

Rather than guarding only `gen_field_hole_fill`, establish an invariant covering every path capable of committing a field decision:

```text
A discarded speculative compilation must not change:
    field types
    pending allocation tokens
    emitted allocation representations
    GC scanning descriptors
    specialization decisions
    re-entry guards
```

This includes `gen_field_lookahead` reached indirectly through `dry()`.

### C. Instrument the representation boundary

For the adversarial run, I would add temporary assertions or diagnostics at three points:

1. `gen_refine_field_hole`: record the previous and new type, field root, and speculation depth.
2. `decide_hole`: record the allocation token and its old and new physical representation.
3. Container stores: assert that the value representation matches the canonical element/key/value type, including boxed and optional cases.

The purpose is to catch the first inconsistent compiler decision, rather than wait for GC corruption.

### D. Check baseline compatibility separately

Run the new probes against both `main` and the PR, but also run the existing accepted-program corpus with particular attention to programs containing ordinary fields named `xs`, `items`, `data`, `values`, etc.

The reason is b04: `self.fholes` is a global name filter, so the dispatch change is not necessarily confined to operations on the newly inferred field itself.

---

## Bottom line

The existing fixes make the actual nested store paths substantially safer. In particular, retaining `o.v` while rereading the **type** is the right approach for Python receiver semantics.

My highest-priority next probes would be:

1. **b01:** preceding read plus nested fill in an `insert` index.
2. **b02:** comprehension-bound receiver, especially with shadowing.
3. **b03:** speculative read of another unresolved field.
4. **b04:** chained method calls with an already-decided field.
5. **b10:** specialization-induced dictionary key collisions.
6. **b12/b13:** allocation rollback followed by pointer-bearing GC stress.

The first three specifically attack gaps in the fixes for the previous review. The fourth may reveal a compiler hang independently of type correctness. The last two test the most consequential invariant of the PR: **an accepted field must never acquire a static type inconsistent with the physical container or its GC scanning policy.**