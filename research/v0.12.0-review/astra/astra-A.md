## Review verdict

**I would hold the release long enough to run findings 1–3 against both versions.** They exercise paths where the new raising adapter can turn a previously correct execution into a different observable result.

There is also an important distinction between the implementation and the release description: the supplied #2105 diff does not establish that *every* object read creates a distinct bound-method identity. In particular, `gen_cmp3` still compares ordinary callables by code and environment for `is`, and the compatibility reference explicitly documents that deviation.

This is a static review of the supplied diffs. I have not executed either Pystachy version. The CPython outputs below are the expected Python 3.13 semantics; the Pystachy predictions and version classifications need verification against your binaries. In particular, the parent of #2082 is not necessarily identical to v0.11.0.

I am interpreting your regression rule literally: a newly introduced `NotImplementedError` is a regression if v0.11.0 compiled the program and produced the correct result, even though that exception is now documented.

---

## 1. Major — previously correct variadic callback through a base-typed variable now raises

**Confidence: high. Introduced by #2105, interacting with #2087.**

```python
from typing import Callable, ClassVar

def last(*args: int) -> int:
    return args[-1]

class Base:
    go: ClassVar[Callable[[int], int]] = abs

class Child(Base):
    go: ClassVar[Callable[[int], int]] = last

def run(obj: Base) -> None:
    try:
        print(obj.go(-7))
    except NotImplementedError:
        print("unsupported")

run(Child())
```

**CPython 3.13:**

```text
-7
```

**Predicted rc.2:**

```text
unsupported
```

**Predicted v0.11.0:**

```text
-7
```

CPython calls `last(child, -7)`. The old unbound implementation calls `last(-7)`. Both return exactly the same result, for every supplied integer.

The new implementation cannot compile the receiver as an element of `*args: int`, so it installs the raising adapter instead.

**Code:**

- #2087, `calls.py`, `gen_instance_callback`: admits the subclass override via `self.class_override(ci, name)`.
- #2105, `calls.py`, `gen_instance_callback`: replaces a null binding adapter with `self.unbound_callback_code(...)`.
- #2105, `gen_unbound_callback_code`: constructs an unconditional `NotImplementedError` adapter.

The base-typed parameter is deliberate: it avoids the documented rejection of a direct read through the replacing class's object.

This would be an expected deviation for a function returning `len(args)`, where v0.11.0 was already wrong. It is a regression for `last`.

---

## 2. Major — a factory-supplied method descriptor defers an exception that must occur during attribute lookup

**Confidence: high if the factory's returned `str.lower` is accepted as a Callable. #2105.**

```python
from typing import Callable, ClassVar

def choose() -> Callable[[str], str]:
    return str.lower

class C:
    low: ClassVar[Callable[[str], str]] = choose()

def argument() -> str:
    print("argument")
    return "ABC"

try:
    print(C().low(argument()))
except TypeError:
    print(C.low(argument()))
except NotImplementedError:
    print("unsupported")
```

**CPython 3.13:**

```text
argument
abc
```

**Predicted rc.2:**

```text
argument
unsupported
```

**Predicted v0.11.0, if accepted:**

```text
argument
abc
```

The subtlety is that `str.lower` is a **method descriptor**, not an ordinary Python function.

In CPython:

1. `C().low` raises `TypeError` during attribute lookup.
2. `argument()` has not yet been evaluated.
3. The handler reads the descriptor through the class, where it remains unbound.
4. `C.low(argument())` executes normally.

The old unbound implementation happens to produce the correct observable behavior by taking the first path instead.

The new implementation appears to manufacture a callable successfully, evaluate `argument()`, and only then raise `NotImplementedError`.

**Code:**

- #2087, `declarations.py`, `gen_callback_source`: recognizes a syntactically visible `str.lower`, but not an arbitrary factory call returning it.
- #2082, `calls.py`, `gen_callback_body`: dispatches on the returned callable's actual adapter.
- #2105, `gen_unbound_callback_code`:

  ```python
  binds = (...) or ft.startswith("fn[c:") or ft.startswith("fn[u:")
  ```

- #2105, `callable_adapter`: puts the exception in the **call body**, not the attribute read.

This is different from the documented case of an ordinary Python function whose *bound call* cannot be compiled. Here CPython never obtains a bound callable in the first place.

A compile-time rejection is fine under the stated rules. If rc.2 accepts this program, the exception timing needs attention.

---

## 3. Major — class reassignment to a function with an unused typed default can introduce `NotImplementedError`

**Confidence: medium-high. #2105, separate class-store path.**

```python
from typing import Callable, ClassVar

def initial() -> int:
    return 10

def replacement(unused: int = 0) -> int:
    return 42

class C:
    go: ClassVar[Callable[[], int]] = initial

obj = C()
C.go = replacement

print(C.go())

try:
    print(obj.go())
except NotImplementedError:
    print("unsupported")
```

**CPython 3.13:**

```text
42
42
```

**Predicted rc.2:**

```text
42
unsupported
```

**Predicted v0.11.0:**

```text
42
42
```

There is no arity problem. The function accepts either zero or one positional argument.

CPython calls `replacement(obj)`, whereas the old implementation can call `replacement()`. Since `unused` is never inspected, both executions return 42.

The receiver is incompatible with the parameter's `int` annotation, however. If the speculative bound-call compilation rejects that conversion, rc.2 now remembers a raising adapter.

**Code:** #2105, `expressions.py`, `gen_class_store`, around line 2005:

```python
code = self.bound_callback_code(ci.name, ci.ftypes[a], ft, prefix)
if code == "null":
    code = self.unbound_callback_code(ci.name, ci.ftypes[a], ft)
self.mstore(RTPTR, code, slot + ".bound")
```

This specifically tests a **subsequent class store affecting an already constructed instance**, not the constructor-time subclass path in finding 1 or the factory dispatcher in finding 2.

If the compiler specializes away the unused parameter and successfully compiles the bound call, this particular reproducer will pass.

---

## 4. Pre-existing — dataclasses bypass callback binding even for `ClassVar`

**Confidence: medium-high.**

```python
from dataclasses import dataclass
from typing import Callable, ClassVar

def increment(x: int) -> int:
    return x + 1

def choose() -> Callable[[int], int]:
    return increment

@dataclass
class C:
    go: ClassVar[Callable[[int], int]] = choose()

try:
    print(C().go(4))
except TypeError:
    print("bound")
```

**CPython 3.13:**

```text
bound
```

**Predicted Pystachy, both versions:**

```text
5
```

`ClassVar` is excluded from dataclass fields. It remains an ordinary class attribute and therefore participates in normal descriptor binding.

CPython effectively attempts `increment(C(), 4)`, which raises `TypeError`.

**Code:** `calls.py`, `gen_instance_callback`:

```python
if self.is_dc(ci.name):
    return v
```

That exemption existed before #2082 and remains in place.

The companion `declarations.py`, `default_binds`, also excludes dataclasses from the `Callable`-specific check:

```python
if is_callable(t) and not self.is_dc(ci.name):
```

For an ordinary dataclass *instance field*, bypassing method binding can be correct: the generated initializer assigns the value to the instance. It is not generally correct for a dataclass `ClassVar`.

I would classify this as pre-existing unless the factory example was previously rejected and only became executable during v0.12.

---

## 5. Pre-existing candidate — repeated reads of a captured closure from an instance-stored callback may retain identity

**Confidence: medium. This also tests a claim specifically made by the rc.2 compatibility reference.**

```python
from typing import Callable, ClassVar

def make(n: int) -> Callable[[int], int]:
    def inner(x: int) -> int:
        return n + x
    return inner

class C:
    go: ClassVar[Callable[[int], int]] = make(10)

a = C()
b = C()
b.go = make(20)

first = a.go
second = a.go

print(first == second)
print(first is second)
print(first is first)
```

**CPython 3.13:**

```text
True
False
True
```

**Suspected Pystachy output:**

```text
True
True
True
```

The assignment to `b.go` is intentional. It forces the compiler to accommodate an instance override, without changing the callback on `a`.

The problem to check is whether the bound callback is constructed once when initializing `a` and then simply loaded on subsequent reads.

**Code:**

- #2082, `gen_instance_callback`, calls `callback_dispatch` for a closure.
- `gen_callback_body` creates the `(receiver, closure)` pair and the callable.
- `expressions.py`, `gen_cmp3`, routes only `==` and `!=` through `callback_dispatch(..., True)`; `is` continues to compare the underlying representation.

If both reads load the same previously constructed pair, they compare identical. Creating a new bound representation on each read of a *mutable class slot* does not necessarily fix the instance-stored path.

The compatibility reference specifically exempts closures held by `ClassVar` from its ordinary callable identity deviation. Consequently, this case is worth testing separately from ordinary function identity.

If v0.11.0 also prints `True, True, True`, it is pre-existing rather than a release blocker.

---

## 6. Pre-existing candidate — shadowing `NotImplementedError` can restore silent unbound execution

**Confidence: medium-low; depends on which function context generates the instance initializer.**

```python
from typing import Callable, ClassVar

def count(*args: int) -> int:
    return len(args)

class Base:
    go: ClassVar[Callable[[int], int]] = abs

class Child(Base):
    go: ClassVar[Callable[[int], int]] = count

def invoke(obj: Base) -> int:
    return obj.go(7)

def construct(NotImplementedError: int) -> Child:
    return Child()

try:
    print(invoke(construct(0)))
except NotImplementedError:
    print("unsupported")
```

**CPython 3.13:**

```text
2
```

**Suspected Pystachy output if the guard is triggered:**

```text
1
```

The documented rc.2 deviation would instead be:

```text
unsupported
```

**Code:** #2105, `calls.py`, `gen_unbound_callback_code`:

```python
if not binds or self.bound("NotImplementedError"):
    return "null"
```

And its caller, `gen_instance_callback`:

```python
return v if code == "null" else callable_with_env(self, o, t, code)
```

Thus, if the compiler detects that the exception name is shadowed while generating this adapter, it can decline the raising adapter and return the original unbound callable.

The source program's local variable named `NotImplementedError` should not alter descriptor semantics.

This would ordinarily be pre-existing because the previous unbound behavior was already wrong. It is nevertheless a hole in the #2105 correctness fix. A compiler-generated exception should ideally reference the builtin exception independently of source-level name resolution, or the program should be rejected.

---

## 7. Minor — ordinary bound-function identity remains a documented deviation, contrary to the release description

**Confidence: high from the supplied code and documentation.**

```python
from typing import Callable, ClassVar

def square(x: int) -> int:
    return x * x

class Base:
    go: ClassVar[Callable[[int], int]] = abs

class Child(Base):
    go: ClassVar[Callable[[int], int]] = square

def check(obj: Base) -> None:
    a = obj.go
    b = obj.go
    print(a == b)
    print(a is b)

check(Child())
```

**CPython 3.13:**

```text
True
False
```

**Predicted Pystachy:**

```text
True
True
```

The function need never be called, so the excess-argument `TypeError` is irrelevant.

The ordinary bound adapter's environment is the receiver itself. Two reads using the same adapter and receiver have the same code and environment, even if they allocate separate callable records.

The #2082 change to `gen_cmp3` explicitly confines callback-specific equality to:

```python
if op in ["==", "!="] and ...:
```

The supplied #2105 diff does not change that comparison.

The compatibility reference explicitly permits this result for ordinary callables. Therefore **this is not a major bug under your rules**. The minor issue is the inconsistency between the release description and the actual documented guarantee.

---

## Additional high-priority verification: hashing and dictionary keys

**No confirmed finding.** The supplied changes alter callable equality but do not include the callable hashing implementation or the dictionary's key comparison implementation. There is a concrete invariant that must be checked before release.

I would run this test immediately after findings 1–3:

```python
from typing import Callable, ClassVar

def make(n: int) -> Callable[[int], int]:
    def inner(*args: int) -> int:
        return n
    return inner

class C:
    go: ClassVar[Callable[[int], int]] = make(1)

obj = C()
C.go = make(2)

a = obj.go
b = obj.go

print(a == b)
print(hash(a) == hash(b))

d = {a: 10}
d[b] = 20

print(len(d))
print(d[a])
```

**CPython 3.13:**

```text
True
True
1
20
```

The reason for choosing a captured, unbindable closure is that #2105 now gives it a fresh `(receiver, closure)` environment when resolving a mutable class slot.

`callback_identity` deliberately normalizes those pairs by unpacking them. If hashing still uses the address of the pair, equal bound methods may hash differently. Similarly, a dictionary that compares the original code/environment representation rather than the normalized identity could retain two equal keys.

Either outcome would be a **major silent wrong result** if introduced by v0.12. A compile-time rejection is not itself a finding unless v0.11.0 accepted the program.

I would not assert that either bug exists without seeing the missing hashing and dictionary paths.

---

## Coverage summary

| Area requested | Result |
|---|---|
| Binding through objects versus classes | Findings 2–4 |
| Subclass overrides through base-typed variables | Findings 1 and 6 |
| Closures and factory results | Findings 2, 4 and 5 |
| Bound-method `==` and `is` | Findings 5 and 7 |
| `hash` and dictionary keys | **No confirmed finding**; targeted test above |
| Saved methods after class replacement | **No finding.** The captured pair retains the original receiver and closure rather than consulting the current class slot. |
| Saved methods after instance replacement | **No finding.** The `own` branch preserves plain instance assignments, and previously returned callables are not visibly mutated. |
| Defaults and `*args` | Findings 1 and 3 |
| Keyword arguments | **No finding** attributable to these diffs. The generated adapters remain positional; no new accepted-but-miscompiled keyword case is established. |
| Receiver and argument evaluation order | Finding 2, specifically descriptor lookup failure before argument evaluation |
| GC rooting of receivers and closures | **No finding** from the supplied code. Both references are represented in the captured tuple; the actual allocator, tracing metadata and safepoint machinery are not included. |
| `staticmethod` and `classmethod` | **No finding.** Already-bound method adapters do not match the new Python-function binding cases. |
| Callable objects without `__get__` | **No finding.** The new fallback recognizes selected function representations rather than every Callable. |
| Newly introduced `NotImplementedError` regressions | Findings 1–3 |

### Release recommendation

The most important question is whether a documented runtime deviation is allowed to supersede the no-regression rule. Findings 1 and 3 test that conflict directly.

Finding 2 is independently important because it concerns **attribute lookup rather than the unsupported bound call**. Even if the release policy deliberately permits previously correct programs to acquire the new documented exception, I would still require the factory-supplied descriptor case to be either rejected or handled at the correct evaluation point.

Finally, I would reconcile `typing.md` with `compatibility.md`: the supplied typing reference still says some incompatible callbacks execute unbound, whereas #2105 is intended to eliminate precisely that behavior.