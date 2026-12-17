## Review summary

I found **three potential release blockers and two minor documentation/implementation inconsistencies** from the supplied compiler diffs.

| Rank | Severity | Feature | Finding | Confidence |
|---|---|---|---|---|
| 1 | Major | #2075 | A class pattern can incorrectly skip a subject's `__class__` property | High, if the property declaration compiles |
| 2 | Major | #2075 | An optional plain-class subject can be folded to a permanent non-match | Medium |
| 3 | Major | #2075 | Removing static elimination of protocol-subject class patterns can regress previously compiling programs | Medium |
| 4 | Minor | #2076 | Empty mapping patterns bypass the documented key-type restriction | High |
| 5 | Minor | #2075 | The protocol and structural-pattern references contradict each other | High |

**Verification status:** This is a source-level review of the supplied diffs, not an execution against either compiler version. I have distinguished predicted major failures from confirmed source-level inconsistencies. In particular, findings 1–3 need execution against the RC before being classified as confirmed blockers. A compile-time rejection of findings 1 or 2 is not itself a blocker.

## 1. Major — Class-pattern type folding can skip an observable `__class__` property

**Feature:** #2075, plain-class patterns.

```python
class Target:
    pass


class Proxy:
    @property
    def __class__(self) -> type[Target]:
        print("class lookup")
        return Target


def check(p: Proxy) -> None:
    match p:
        case Target():
            print("matched")
        case _:
            print("missed")


check(Proxy())
```

**CPython 3.13 output:**

```text
class lookup
matched
```

**Predicted Pystachy output, if accepted:**

```text
missed
```

**Why:** CPython's class-pattern machinery performs an `isinstance`-equivalent test. When the subject's actual type is not a subclass of the requested class, that test can consult the subject's `__class__` attribute. A property can therefore affect both the result and the observable side effects of the test.

In `src/pystachy_compiler/patterns.py`, `pattern_static` now says:

```python
return 0 if t != "" and t != cls and t != "dyn" and not self.is_iface(unopt(t)) else -1
```

For `t == "Proxy"` and `cls == "Target"`, that returns `0`. The static-read handling in `expressions.py` reads the subject and the pattern class, but does not perform the subject's `__class__` lookup.

The non-static path in `pattern_expr` has the same underlying issue:

```python
return self.ptr_cmp("!=", value, Val("null", "None")) if value.t == cls else Val("false", "bool")
```

Crucially, `plain_pattern_class` checks restrictions on **the pattern class**, `Target`. It does not establish that the different subject class, `Proxy`, has ordinary `__class__` behavior.

This is not merely a missed optimization opportunity: it can lose a print and select the wrong case.

**Release classification:** New major if accepted with the predicted behavior. The plain `Target()` pattern was outside the old dataclass-only support.

**Suggested fix:** Before concluding that an unrelated concrete subject cannot match, establish that its instance check cannot observe a customized `__class__`, or reject that combination.

---

## 2. Major — Optional plain-class subjects may always miss

**Feature:** #2075, plain-class patterns.

```python
class Box:
    pass


def classify(value: Box | None) -> str:
    match value:
        case Box():
            return "box"
        case _:
            return "other"


print(classify(Box()))
print(classify(None))
```

**CPython 3.13 output:**

```text
box
other
```

**Predicted Pystachy output if the optional type is retained as a distinct type:**

```text
other
other
```

**Why:** There is an asymmetry in the new code's treatment of optional types.

`pattern_class_subject` explicitly removes optionality when checking for a union:

```python
if is_union(unopt(t)):
    self.err(...)
```

The newly added protocol handling also explicitly removes optionality:

```python
self.is_iface(unopt(t))
```

But the ordinary-class comparison in `pattern_static` uses the original type:

```python
t != cls
```

And the final ordinary-class check in `pattern_expr` likewise requires:

```python
value.t == cls
```

If the compiler represents the parameter as an optional `Box` type distinct from `Box`, the static test concludes that the subject cannot match. Even if static folding is bypassed, the latter check can return constant false instead of testing whether the underlying `Box` pointer is non-null.

I deliberately used `Box()` without field patterns to isolate the class test from field extraction.

**Important qualification:** The supplied diff does not show `pattern_type` or the complete representation of optional class references. If either already canonicalizes an optional class to the underlying nullable class pointer type, this particular reproducer will pass. That is the principal uncertainty in this finding.

**Release classification:** New major if reproduced for plain classes. The analogous dataclass comparison existed before #2075, so any equivalent failure on an already-supported dataclass pattern should be classified separately as pre-existing.

**Suggested fix:** If optional classes have distinct compiler types, compare the underlying class type and perform the null test at runtime. Ensure field extraction uses the corresponding narrowed type.

---

## 3. Major — Newly live protocol-subject cases can cause a compilation regression

**Feature:** #2075, class patterns with protocol subjects.

```python
from dataclasses import dataclass
from typing import Protocol


class Reader(Protocol):
    def read(self) -> int: ...


@dataclass
class Point:
    x: int

    def read(self) -> int:
        return self.x


class Other:
    def read(self) -> int:
        return 7


def read(p: Reader) -> int:
    match p:
        case Point():
            return p.x
        case _:
            return p.read()


print(read(Other()))
```

**CPython 3.13 output:**

```text
7
```

**Predicted v0.11.0 behavior:** Compiles and prints:

```text
7
```

**Predicted RC behavior:** A compilation error when resolving `p.x` through the `Reader` protocol, unless the compiler also narrows the original subject variable inside the successful case.

**Why:** This is a regression candidate specifically arising from the change in static elimination.

Before #2075, `pattern_static` used:

```python
return 0 if t != "" and t != cls and t != "dyn" else -1
```

For a known `Reader` subject and a `Point` pattern, the test was statically false. For this particular complete program, that was the correct result: the only supplied object is an `Other`. The compiler could eliminate the first case without resolving its body.

The RC instead keeps the test live:

```python
return 0 if t != "" and t != cls and t != "dyn" and not self.is_iface(unopt(t)) else -1
```

The added narrowing in `pattern_expr` is:

```python
elif self.is_iface(unopt(value.t)):
    value = self.iface_narrowed(value, cls)
```

That narrowing is in the generated **pattern-field extraction** path. It does not, in the supplied diff, narrow ordinary source references to the original variable `p` inside the case body.

The distinction matters here: `case Point()` has no extracted fields at all. The subsequent `p.x` is an ordinary attribute expression, and `Reader` has no declared attribute `x`.

This is valid Python: whenever that branch is selected, `p` has passed the `Point` class test.

**Release classification:** Major only if v0.11.0 actually compiles and runs the program and the RC rejects it. This needs a two-version run. If both reject it, it is not a new regression.

**Suggested fix:** Propagate successful class-pattern narrowing to the original subject variable where it is safe to do so, consistently with the existing protocol `isinstance` narrowing. Alternatively, retain static impossibility analysis where the set of possible implementations proves that the pattern cannot match.

---

## 4. Minor — Empty mapping patterns bypass the documented key-type restriction

**Feature:** #2076, mapping patterns.

```python
def check(d: dict[float, int]) -> None:
    match d:
        case {}:
            print("mapping")
        case _:
            print("other")


check({1.5: 7})
```

**CPython 3.13 output:**

```text
mapping
```

**Predicted Pystachy output:**

```text
mapping
```

The issue here is not the output. It is acceptance of a case the compatibility reference says is unsupported.

`docs/language/semantics.md` says that mapping patterns of a dict whose keys are of another type remain unsupported.

However, `patterns.py`, `pattern_static`, implements:

```python
if node.kind == "matchmap":
    return 0 if never_mapping(t) else (1 if node.s == "0" else -1) if is_dict(t) else -1
```

For an empty mapping pattern, the key count is zero. Any recognized dict type is therefore accepted as a statically successful match.

The non-static implementation agrees:

```python
if node.s == "0":
    return Val("true", "bool")
```

There are no `matchkey` nodes in this example, so no later key-type check can enforce the documented restriction.

More generally, the `matchkey` implementation checks whether the key type equals the dict's key type, rather than explicitly restricting both to `str` and `int`:

```python
if not is_dict(value.t) or targs(value.t)[0] != kt:
    self.err(...)
```

That suggests some nonempty patterns with matching alternative key types may also be accepted, subject to ordinary dict operation support.

**Release classification:** Minor. Correct behavior for a broader set of programs is not a silent wrong result.

**Suggested fix:** Document empty mapping patterns as supported for all concrete dict key types if that is intentional. Otherwise, centralize the key-type restriction in the mapping-subject validation rather than relying on individual key checks.

---

## 5. Minor — The protocol and pattern documentation disagree about class patterns

**Feature:** #2075, class patterns with protocol subjects.

```python
from typing import Protocol


class Value(Protocol):
    def get(self) -> int: ...


class Box:
    def __init__(self, x: int) -> None:
        self.x = x

    def get(self) -> int:
        return self.x


def show(v: Value) -> None:
    match v:
        case Box(x=n):
            print(n)
        case _:
            print("other")


show(Box(42))
```

**CPython 3.13 output:**

```text
42
```

**Predicted Pystachy output:**

```text
42
```

Again, the expected execution is correct. The inconsistency is in the published support contract.

`docs/language/typing.md` lists:

> `isinstance()` with a builtin type and class patterns are compilation errors.

But `docs/language/semantics.md` says:

> For a dynamic `Any` or `Protocol` subject, a class pattern tests `isinstance()` and reads the typed fields of the object it finds.

The new implementation in `patterns.py` explicitly supports the latter:

```python
if self.is_iface(unopt(value.t)):
    return self.iface_isinst(value, node.kids[1])
```

and:

```python
elif self.is_iface(unopt(value.t)):
    value = self.iface_narrowed(value, cls)
```

The restriction that remains is using a protocol as the **pattern class**, not using a protocol-typed value as the subject.

**Release classification:** Minor documentation defect.

**Suggested fix:** Update `typing.md` to distinguish `match protocol_value: case ConcreteClass(...)` from `match value: case ProtocolName(...)`.

---

## Other areas checked — No finding

The following are the areas where I did not identify another concrete, defensible failure from the supplied code.

| Area | Result | Reason |
|---|---|---|
| Ordinary protocol implementations with narrower parameters | **No finding** | `gen_iface_signature` explicitly checks the mapped implementation parameter against the protocol's `object` parameter and rejects a concrete narrower type. |
| Positional-only and keyword protocol parameters | **No finding** | The new check uses the implementation parameter index established by the existing signature-matching logic, rather than assuming identical parameter names. |
| Bound protocol methods | **No finding** | I did not establish a path that bypasses the signature check merely by saving the method before calling it. |
| Callable fields, properties and `__getattr__` supplying protocol methods | **No finding** | The supplied #2074 diff does not include the full callable-adapter validation paths. I cannot independently verify those paths from the excerpt, but have not inferred a bug solely from their absence. |
| Builtin protocol implementations accepting `object` | **No finding** | The documentation describes specialized restrictions, and the relevant builtin adapter implementations are not shown. |
| Duplicate literal mapping keys | **No finding** | CPython rejects duplicate literal keys during compilation, including equal numeric keys of different literal types. Such examples do not provide valid runtime-output reproducers. Dotted keys are explicitly rejected. |
| Missing mapping keys | **No finding** | The generated membership tests precede indexing, with conjunction short-circuiting. An ordinary missing key therefore fails the pattern rather than raising `KeyError`. |
| Mapping guards | **No finding** | The new mapping nodes participate in the existing staged-capture lowering. No new guard-specific binding path is apparent. |
| `**rest` identity and mutation | **No finding** | The lowering constructs a fresh `{**subject}` and removes keys from the copy rather than modifying or aliasing the original dict. |
| `**rest` key order | **No finding** | The implementation deliberately uses a fresh dict merge, followed by removals, rather than reconstructing a dict from an unordered collection of keys. |
| Integer, boolean and float key equality | **No finding** | `key_misses` specifically avoids statically concluding that two numeric key types cannot compare equal. The subsequent rejection of differing numeric types is documented. |
| Nested mapping patterns | **No finding** | Values are staged before recursive subpattern evaluation. This avoids re-reading a later value after an earlier equality callback mutates its source dict. |
| Subject mutation during a guard | **No finding** | The subject object is retained, while later cases perform their own mapping tests and lookups. The new code does not cache mapping contents across cases. |
| `defaultdict` and dict subclasses | **No finding** | The membership-before-indexing approach avoids the ordinary missing-key insertion problem. General dict-subclass matching is documented as unsupported. The excerpt does not establish an accepted subclass path that incorrectly bypasses an overridden `get`. |
| Properties as pattern fields | **No finding** | `pattern_field` requires initialized plain fields and excludes methods. Unsupported descriptor access being rejected is permissible. Finding 1 concerns the separate subject-type test. |
| Excess positional patterns and malformed `__match_args__` | **No finding** | `plain_match_args` and `pattern_field` reject these cases rather than guessing a field layout. |
| Positional versus keyword subpatterns | **No finding** | Positional labels are resolved through the literal `__match_args__` tuple. The existing class-pattern machinery handles the resulting names. |
| Attribute side effects and evaluation order | **No finding beyond #1** | The class-pattern lowering stages selected attributes before processing their subpatterns. The mapping lowering follows the same model. |
| Failed matches and partial bindings | **No finding** | Staging until full pattern success is consistent with the documented behavior. The possibility permitted by Python's language specification of retaining partial bindings is not by itself a concrete CPython 3.13 differential. |
| GC rooting, LLVM validity and memory safety | **No finding** | The excerpts do not expose a concrete unrooted allocation, invalid pointer lifetime, or invalid IR construction. The implementation of the generated temporaries and their root tracking would be needed for a stronger assessment. |

## Release recommendation

Run **findings 1, 2 and 3 first**, in both JIT and AOT modes where practical.

- **Finding 1** is the strongest semantic blocker candidate: the type-folding rule fails to account for an observable Python operation.
- **Finding 2** is a small, high-value test of optional-reference representation.
- **Finding 3** specifically warrants comparison with v0.11.0 because its severity depends on whether previously eliminated code is now compiled.

Findings 4 and 5 do not justify delaying the release.

I would **not certify the RC as clear of major bugs based on the diffs alone**, but I also would not count any of the three predicted failures as a confirmed release blocker without the corresponding compiler results.