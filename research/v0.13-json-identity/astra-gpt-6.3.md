## Verdict: Request changes

I would not merge this as a performance-only change yet. The backward dataflow is reasonably conservative about **syntactic uses of locals**, but a few of its semantic assumptions are stronger than the facts established by the code.

The most important distinction is between *a local's identity never being read again* and *the object represented by that local no longer needing to exist*. Those are not equivalent under Python's `id()` semantics.

There is also a definite flaw in the binding-generation representation: a finite wrapping generation counter is not equivalent to clearing a sharing flag.

I reviewed the supplied diff and context statically. I have not run Pystachy or inspected the rest of its runtime. In particular, I would not claim a reproducible Pystachy miscompilation involving a builtin subclass without establishing that the compiler accepts the program, preserves the subclass, and dispatches its overridden operations. I distinguish those issues below.

| Finding | Severity | Confidence |
|---|---|---|
| Generation wraparound can resurrect stale sharing | High, although extremely unlikely in practice | Defect in the representation |
| Identity liveness does not account for observable object lifetime through `id()` | High | Analysis limitation; runtime-dependent manifestation |
| Numeric and sequence proofs do not establish exact builtin semantics | High | Conditional on runtime typing and dispatch |
| `len()` inertness can allow a mutation across a missing barrier | High | Conditional on runtime typing and dispatch |
| Frame-local observation is not covered by the bailout | High | Conditional on supported introspection |
| Generation slots require initialization and coverage of all rebinding paths | High if violated | Requires inspection outside the diff |

## 1. Defects and limitations visible in the new code

### 1.1. A generation counter can resurrect an invalid sharing relationship

**Locations:** `dynamic.py:gen_lazy_on`, `gen_lazy_share`, `gen_lazy_store`, `gen_lazy_resolve`; `variables.py:gen_store_name` around line 2384.

The old representation implemented this transition:

```text
share:       flag = true
rebind:      flag = false
```

The new representation implements:

```text
share:       flag = true; gen = rev
rebind:      rev = rev + 1
is_shared:   flag && rev == gen
```

These representations are not equivalent over an unbounded execution. In particular, after exactly \(2^{64}\) rebinding stores to an i64 revision counter, the old sharing relationship becomes valid again according to `lazy_on`, even though it has long since ended.

A program exhibiting the problematic state is:

```python
# pystachy: dynamic-any
from typing import Any

class P:
    def __init__(self, pos: int) -> None:
        self.pos = pos

def same(a: Any, b: Any) -> None:
    print(a is b, a == b)

def test(p: P, limit: int) -> None:
    x = p.pos
    i = 0
    while i < limit:
        x = 997
        x = 998
        x = 999
        x = 1000
        i += 1
    same(x, p.pos)

test(P(int("1000")), 4611686018427387904)
```

**CPython 3.13 output**, upon completion:

```text
False True
```

The original field value is a dynamically constructed integer. The eventual value of `x` is a different integer object with the same numeric value.

**Expected Pystachy failure mode:** If the loop remains lazy and the revision additions are ordinary wrapping LLVM additions, the counter returns to its saved generation. `lazy_resolve` can consequently associate `x` with the field's box again, producing:

```text
True True
```

If instead the emitted addition has a no-signed-wrap assumption, signed overflow creates a different LLVM correctness problem even earlier.

This is not a practical-duration regression test. It is a counterexample to the invariant that the optimization relies on. It is especially relevant because the PR expressly promises no semantic changes.

**Recommendation:** Make sharing invalidation permanent until the next explicit share. Alternatively, use a wrapping increment with explicit invalidation on wrap, so that equality cannot reactivate an old generation. Test the state machine with a reduced-width counter in a unit test.

The generation-based approach may be worth retaining for performance, but it needs a non-resurrection invariant.

---

### 1.2. Identity liveness does not imply object-lifetime liveness

**Locations:** `analysis.py:id_stmt`; `dynamic.py:gen_id_move`, `gen_id_quiet_copy`, `gen_lazy_barrier`; `statements.py:gen_stmt_main` around line 863.

Consider:

```python
# pystachy: dynamic-any
from typing import Any

def token(x: Any) -> int:
    return id(x)

def test(n: int) -> None:
    a = n + 1000
    b = a
    saved = token(a)
    a = 0

    reused = False
    i = 0
    while i < 100000:
        if token(n + 1000) == saved:
            reused = True
            break
        i += 1

    print(reused, b > 0)

test(1)
```

**CPython 3.13 output:**

```text
False True
```

This is not a test that depends on a particular allocator reusing addresses. CPython **cannot** reuse `saved` for any of those newly constructed integer objects, because the original object is still alive through `b`.

The new analysis concludes:

- `b`'s only subsequent read is `b > 0`.
- Therefore `b`'s object is dead at the end of `b = a`.
- Therefore `id_quiet_copy` can avoid preserving the identity relationship between `a` and `b`.
- Once `a` is rebound, there may be no remaining reference to the box whose identity was returned by `token`.

The prior implementation had a reason to preserve that relationship: `a` was read again after the copy.

**Expected Pystachy failure mode:** If `id()` uses an identity associated with recyclable box storage, and the GC can reclaim that storage, this program can produce:

```text
True True
```

Whether it actually does depends on the runtime's identity allocation scheme, rooting, and collector behavior. The analysis gap is visible; the observable regression is not established without that runtime information.

The same issue applies to the new last-observable-read rule in `gen_id_move`. Giving an object's identity away to an argument is not necessarily safe merely because subsequent reads of the source local are numeric.

This differs from the usual problem of preserving `is` between two explicitly compared variables. Here the observer retains only an integer identity token.

**Recommendation:** Establish and document one of the following:

- Object identities are never recycled in a way observable during the lifetime of logically live scalar aliases.
- Numeric aliases retain an appropriate identity/lifetime root even when subsequent reads need no box.
- The optimization backs off where identity can escape and the runtime cannot preserve this property.

I would run a dedicated forced-collection and allocator-reuse test for this. Ordinary equality/identity test pairs do not exercise this property.

## 2. Potential miscompilations requiring runtime or frontend confirmation

### 2.1. `id_num` proves a type spelling, not necessarily exact numeric behavior

**Locations:** `analysis.py:id_num`, `id_cmp`, `id_bool`, `id_expr`, `id_stmt`'s numeric augmented-assignment branch; `dynamic.py:gen_id_live`.

This is the largest practical soundness question in the PR.

For example:

```python
if k == "name":
    return ty.get(e.s, "") in ["int", "float"]
```

and:

```python
if p not in other and ... and f.ptypes[j] in ["int", "float"]:
    nums.append(p)
```

These are sufficient only if the compiler guarantees that the represented values have the relevant builtin behavior. In Python, `isinstance(x, int)` is not such a guarantee.

#### Arithmetic can observe and return the other operand

```python
# pystachy: dynamic-any
from typing import Any

class Echo(int):
    def __add__(self, other: int) -> int:
        return other

def same(a: Any, b: Any) -> None:
    print(a is b, a == b)

def test(a: int, operand: int) -> None:
    x = a
    same(operand + x, a)

v: Any = Echo(1)
test(int("1000"), v)
```

**CPython 3.13:**

```text
True True
```

If `operand` retains its subclass while being classified as `int`, the dataflow behaves as follows:

1. `id_num(operand)` and `id_num(x)` both succeed.
2. `id_expr` classifies `operand + x` as `ID_FRESH`.
3. It discards the operand-alias bits.
4. `x` becomes identity-dead after its copy.
5. The copy need not preserve `a`'s box.

But `Echo.__add__` receives `x` as an object and returns that very object.

**Expected Pystachy failure if those conditions hold:**

```text
False True
```

There is a corresponding problem with unary negation:

```python
# pystachy: dynamic-any
from typing import Any

class Sticky(int):
    def __neg__(self) -> int:
        return self

def same(a: Any, b: Any) -> None:
    print(a is b)

def test(a: int) -> None:
    x = a
    same(-x, a)

v: Any = Sticky(1000)
test(v)
```

**CPython:** `True`.

**Potential Pystachy result:** `False`, assuming it retains the subclass operation but loses the original identity through the quiet copy.

If Pystachy rejects numeric subclassing, specializes `operand` to `Echo`, or otherwise excludes such values from this lowering, these particular programs are not regressions. That needs to be established rather than inferred from the static annotation.

#### Comparisons can also observe numeric objects

This is not confined to `ID_FRESH`:

```python
# pystachy: dynamic-any
from typing import Any

kept: list[Any] = []

class Watch(int):
    def __eq__(self, other: object) -> bool:
        kept.append(other)
        return True

def same(a: Any, b: Any) -> None:
    print(a is b)

def test(a: int, w: int) -> None:
    x = a
    if w == x:
        same(kept[0], a)

v: Any = Watch(1)
test(int("1000"), v)
```

**CPython:** `True`.

**Potential Pystachy result:** `False`.

`id_cmp` classifies the comparison as having no identity-observing behavior. The callback actually stores the object.

Removing `ID_FRESH` alone would not fix this class of problems. Numeric truth testing, comparison, arithmetic whose result is unused, and numeric augmented assignment all require an appropriate builtin-operation proof.

#### The numeric-result invariant is also too strong even for exact builtins

For example:

```python
def f(x: int) -> None:
    y = x ** 0.5
    print(type(y).__name__)

f(-1)
```

**CPython 3.13:**

```text
complex
```

`id_num` accepts the expression and can propagate numeric membership to `y`.

I do not see a direct identity regression from the builtin complex result alone. Pystachy might also reject this program. Nevertheless, the comment that these expressions always produce an int or float is not literally true of Python. The compiler should prove the property it needs—absence of identity-observing dispatch and appropriate alias behavior—not rely on a stronger, inaccurate statement.

---

### 2.2. Index and slice operations have the same exactness requirement

**Locations:** `analysis.py:id_seq`, `id_num`'s `index` case, and `id_expr`'s `index`/`slice` cases.

The analysis drops the identity bits of an index or slice bound:

```python
acc[0] = acc[0] | sub[0]
```

That is correct for the relevant builtin operations on exact builtin receivers and builtin numeric indices. It is incorrect for an overriding `__getitem__`.

```python
# pystachy: dynamic-any
from typing import Any

class EchoIndex(list[int]):
    def __getitem__(self, index: int) -> int:
        return index

def same(a: Any, b: Any) -> None:
    print(a is b, a == b)

def test(a: int, values: list[int]) -> None:
    x = a
    same(values[x], a)

v: Any = EchoIndex()
test(int("1000"), v)
```

**CPython:**

```text
True True
```

**Potential Pystachy result:**

```text
False True
```

The analogous slice operation can expose `slice.start`, `slice.stop`, and `slice.step` to a user implementation.

There is a second, independent requirement concerning the contents of a sequence. Even an exact builtin list can contain subclass instances or values inconsistent with its annotation if dynamic mutation through `Any` is permitted. `id_num` currently treats an item of `list[int]` or `list[float]` as another proven numeric operand without establishing the runtime contents invariant itself.

**Recommendation for both 2.1 and 2.2:** Reuse a compiler-wide predicate that proves the actual operation will be lowered to the appropriate non-dispatching builtin operation, including the runtime representation and any accepted subtype conversions. If that proof is unavailable before inference, remain conservative or perform the optimization later.

---

### 2.3. The new `len()` classification can miss a necessary lazy barrier

**Locations:** `expressions.py:gen_scalar_read_value`, `gen_sized_receiver`; `dynamic.py:gen_lazy_value`, `gen_lazy_barrier`; also `analysis.py:id_num`.

The new code checks the static receiver type:

```python
t = self.scalar_receiver(n)
return (
    t == "str" or t == "bytes" or is_list(t)
    or is_dict(t) or is_set(t) or is_tuple(t)
)
```

The builtin callee shadowing checks are good, but they answer a different question from whether the receiver overrides `__len__`.

The important regression test is a mutation of the lazy field to an **equal but distinct** object during `len()`:

```python
# pystachy: dynamic-any
from typing import Any

class P:
    def __init__(self, pos: int, data: list[int]) -> None:
        self.pos = pos
        self.data = data

class MutatingList(list[int]):
    def __len__(self) -> int:
        p.pos = p.pos + 0
        return 0

def same(a: Any, b: Any) -> None:
    print(a is b, a == b)

def test(obj: P) -> None:
    x = obj.pos
    n = len(obj.data)
    same(x, obj.pos)
    print(n)

data: Any = MutatingList()
p = P(int("1000"), data)
test(p)
```

**CPython 3.13:**

```text
False True
0
```

The `+ 0` is deliberate. The field's numeric value remains unchanged, so a value-based check cannot detect the invalid sharing relationship.

If the subclass is preserved and `len()` dispatches to it:

1. `x` starts sharing `obj.pos`'s identity.
2. `len(obj.data)` is treated as inert.
3. `__len__` changes `obj.pos`.
4. The eventual barrier resolves `x` using the field's **new** identity.

**Potential Pystachy result:**

```text
True True
0
```

A callback that raises after mutating the field is another important variant, although the enclosing `try` should also exercise the conservative barrier handling.

The old `gen_lazy_value` already special-cased `len()` of a plain name, so the risk is not entirely new. The PR expands it to fields and other scalar-read contexts. The field case above is therefore the one I would prioritize when comparing against main.

The comment citing `builtin_bases` may well be backed by a sufficient invariant elsewhere. I would require that invariant to be demonstrated, particularly for values routed through `Any`.

---

### 2.4. The frame-introspection bailout is incomplete

**Location:** `dynamic.py:gen_id_live`.

The bailout is:

```python
if k == "name" and st.s in [
    "locals", "vars", "eval", "exec", "breakpoint"
]:
    return
```

That covers some obvious direct observations. It does not establish that no frame observer exists.

For example:

```python
# pystachy: dynamic-any
import sys

def test(a: int) -> None:
    x = a
    print(sys._getframe().f_locals["x"] is a, x > 0)

test(int("1000"))
```

**CPython 3.13:**

```text
True True
```

The index `"x"` is a string literal, not a `name` node. The only ordinary read of `x` is the numeric comparison.

Consequently, the liveness analysis can classify `x` as identity-dead after `x = a`.

**Potential Pystachy result:**

```text
False True
```

That would occur if frame materialization boxes the scalar independently of `a`.

A simpler evasion of the name-based bailout, if builtin aliases are supported, is:

```python
# pystachy: dynamic-any
snapshot = locals

def test(a: int) -> None:
    x = a
    print(snapshot()["x"] is a, x > 0)

test(int("1000"))
```

**CPython:** `True True`.

The bailout also cannot see a frame reader invoked from an arbitrary helper, or a tracing function installed outside the function being compiled.

This is not a demand to implement CPython's entire tracing and frame machinery in a typed Python subset. If these features are unsupported, these are not counterexamples to the compiler's supported language. But the optimization must be disabled for any supported execution mode capable of exposing locals this way.

In particular, a blacklist of five source-level names is not a sound frame-escape analysis by itself.

## 3. `ID_FRESH`: CPython 3.13 behavior

I would **not** report ordinary exact-int addition and subtraction as a demonstrated regression on their own.

The comment is nevertheless inaccurate:

```python
ID_FRESH = ["+", "-"]
# an int's or float's sum or difference is never an operand's object
```

A direct CPython test:

```python
def check(x: int) -> None:
    print(x is x + 0, x is x - 0, x is -x)

check(int("1000"))
check(int("1"))
check(int("0"))

b = True
print(b is b + 0, type(b + 0).__name__)

f = float("1000.5")
print(f is f - 0.0, f is f + 0.0, f is -f)
```

**CPython 3.13:**

```text
False False False
True True False
True True True
False int
False False False
```

The relevant distinctions are:

| Operation | CPython behavior |
|---|---|
| Exact, non-cached integer `x + 0`, `x - 0` | Equal but distinct integer |
| Cached integer `x + 0`, `x - 0` | Can be the original cached object |
| Unary `-0` | The cached zero object |
| `True + 0` | An `int`, not the `True` object |
| Exact float `f - 0.0` | New float object |
| Exact float unary negation | New float object |
| Overriding numeric subclass | Can return an operand or run arbitrary Python code |

The small-int case is important, but it is not automatically a correctness failure for this optimization.

If dynamic boxing always canonicalizes the same cached integer values as CPython, a cached identity can be reconstructed from the numeric value. Keeping the source's individual identity box is unnecessary in that case.

The required property is something closer to:

> The result does not depend on an operand's non-reconstructible object identity, and evaluation does not expose that identity.

I would change both the comment and the justification to express that property. I would also add explicit tests for cached identities under `Any`, including zero, negative cached values, and the cache boundaries.

The existing conservatism around `%`, shifts, bitwise operations, and unary `+` is appropriate. It is particularly good that the implementation has not generalized `ID_FRESH` to every arithmetic operator.

## 4. Binding-only type inference review

**Location:** `dynamic.py:gen_id_live`, approximately lines 2324–2407.

There are several good safeguards here. I do not see a straightforward counterexample in which an ordinary `Any` parameter or arbitrary call result becomes a numeric local merely because of a later numeric assignment.

| Binding source | Treatment in supplied code | Assessment |
|---|---|---|
| `Any` parameter | Not seeded as numeric; excluded from the ordinary local candidate loop | Good |
| Parameter statically `int` or `float` | Seeded, then checked against all collected rebindings | Good, subject to runtime exactness |
| Local assigned an ordinary call | `id_num(call)` rejects it except recognized `len()` | Conservative |
| Annotated assignment | `targets` puts its target in `other` | Conservative |
| `for` target | Excluded through `odd` and `targets` | Good |
| `with ... as` target | Excluded through `odd` and `targets` | Good |
| `except ... as` target | Explicitly added to `other` | Good for identity analysis |
| Tuple/list/starred target | Excluded by recursive target collection, assuming `target_names` handles starred nodes | Conservative |
| Chained assignment | Targets excluded by `targets` | Conservative |
| Walrus, including comprehensions | `bound_in`, plus existing walrus collection | Good for traversed scopes |
| Match capture | `bound_in` handles `pattern` names | Good for identity analysis |
| Nested definition's own name | Added to `other` | Good |
| Names bound inside another function | Function body is skipped | Correct for distinct scopes |
| Closure cells | Excluded through `self.cells` | Essential; should verify population timing |
| Global/nonlocal declarations | Excluded through existing `odd` collection | Good |
| Deleted names | Excluded through existing `deleted` collection | Good |

The fixed-point removal algorithm is also appropriate for ordinary numeric-copy cycles. A cycle that has a nonnumeric incoming binding should eventually lose its numeric classification.

There are three caveats.

### 4.1. Definition-time expressions do not necessarily belong to the nested scope

The traversal skips an entire definition, class, subclass, or lambda node:

```python
if k == "def" or k == "class" or k == "subclass" or k == "lambda":
    ...
    continue
```

But Python evaluates default expressions, decorators, class bases, and some other definition-time expressions in the surrounding scope.

For instance:

```python
class Echo:
    def __add__(self, other: int) -> int:
        return other

def test(a: int) -> None:
    operand = 0

    def inner(value=(operand := Echo())) -> None:
        pass

    x = a
    print((operand + x) is a)

test(int("1000"))
```

**CPython:** `True`.

The supplied `bound_in` also explicitly skips the definition subtree. If the other binding collectors do not account for this enclosing-scope assignment, `operand` could incorrectly remain numeric.

**Potential Pystachy result:** `False` if this syntax is supported and the runtime operation is dispatched dynamically. Rejection or exclusion through another collector would avoid the issue.

I would inspect `walrus_names`, the parser's representation of defaults and decorators, and the frontend restrictions before deciding this is reachable.

### 4.2. Parameter types and defaults need to describe actual entry values

Default arguments are not ordinary assignment nodes in the function body. Thus, the numeric seed for a parameter relies entirely on `f.ptypes`.

That is fine if the calling convention, specializations, and default-argument lowering enforce that type and its required representation. It is not a proof supplied by this analysis.

The same question applies to nullable defaults, sentinel parameters, and builtin-subclass arguments.

### 4.3. Field facts should ideally be collected after all exclusions are known

`gen_id_live` populates `ty["o.f"]` during the same traversal in which it is still discovering entries for `other`.

```python
if o in f.params and o not in self.assigned and o not in other ...:
    ...
    ty[o + "." + st.s] = t
```

There is no subsequent removal of a field fact solely because `o` was later added to `other`.

The existing `self.assigned`, `odd`, and `bound_in` checks may cover every supported rebinding case, so this is not a demonstrated failure. But it makes correctness depend on the completeness and timing of several other collectors.

A straightforward hardening would be to finish collecting bindings and exclusions before deriving any field facts.

The 62-bit cap itself appears safe: a local that does not receive a bit cannot pass `id_dead`, and assignment into an untracked destination takes the conservative path.

## 5. Control-flow and expression dataflow

I checked the requested statement forms against the actual transfer functions. Most are more conservative than the description might suggest.

### `try`, `finally`, `with`, `for`, and `match`

These are **not** treated as transparent blocks by the new analysis. They take the fallback:

```python
live = out | name_bits(n, bits) | brk | cont
```

That includes the names anywhere within those statement subtrees.

For example:

```python
# pystachy: dynamic-any
from typing import Any

def same(a: Any, b: Any) -> None:
    print(a is b)

def test(a: int) -> None:
    x = a
    try:
        x = 1 // 0
    except ZeroDivisionError:
        same(x, a)

test(int("1000"))
```

**CPython:** `True`.

**Expected Pystachy from the supplied dataflow:** `True`.

The assignment inside the `try` does not get an individually recorded identity mask, and the enclosing statement keeps `x` live because the handler names it.

The same conservatism applies to `finally`, including a `return`, `break`, or `continue` that must execute cleanup code. The fallback includes the loop continuation and break liveness masks as well.

I therefore do **not** find the usual missing-exceptional-edge bug here for explicitly named locals. If future work starts recursively analyzing the bodies of `try` statements, that conclusion will need to be revisited.

### Unknown expressions and statements

The fallback in `id_expr` adds every syntactically mentioned tracked name to both observed and alias masks.

That is conservative for:

- `is` and `is not`;
- membership tests;
- comprehensions and generator expressions;
- lambdas;
- f-strings;
- unrecognized operators;
- starred and double-starred calls;
- arbitrary container construction.

The statement fallback similarly covers `assert`, `del`, unsupported augmented assignment, and nested definitions.

This does not account for implicit access to locals, as described in finding 2.4. But running user code is not itself sufficient to make all local objects observable. With no escaping cells or available frame inspection, unknown code cannot ordinarily name an arbitrary caller local.

### Conditional expressions and Boolean operators

The separation between `acc[0]` and `acc[1]` is useful and mostly correctly implemented.

In particular:

- `x or y` and `x and y` can return an operand; the alias bits are retained.
- `x if condition else y` preserves the branch alias bits.
- The condition is visited even though `id_num(ifexp)` only tests its result branches.
- `not x` returns a boolean rather than an alias of `x`.
- Unknown truth-testing behavior causes the tested operand's identity to be observed.

I do not see an ordinary alias-loss bug in these transfers, assuming the numeric facts are sound.

### Augmented assignment

For a proven builtin numeric local, killing the old binding with a fresh arithmetic result is reasonable, subject to the cached-identity qualification above.

For unknown or nonnumeric augmented assignments the fallback is conservative.

The problem is an operand incorrectly classified as an exact numeric operand. For example, an overridden `__iadd__` can inspect or retain its right operand or return its original receiver. That is another instance of finding 2.1.

### Loop fixed points

The `while` transfer correctly distinguishes:

- normal test failure, including the `else`;
- `break`, which bypasses the `else`;
- `continue`, which returns to the head;
- the next iteration's liveness.

The iteration is monotone over a bounded bitset. Recording masks only after convergence avoids accumulating intermediate guesses.

### Generators and `await`

The initial guard in `gen_lazy_fields` excludes generator functions and bodies containing `await`.

That addresses the obvious suspension/resumption issue for this optimization. I would verify that all supported generator-like forms set `f.gen` appropriately, but the new code is not visibly applying this optimization to ordinary generators.

## 6. Mask lookup and recompilation

**Locations:** `analysis.py:id_stmt`'s recording code; `dynamic.py:gen_id_dead`.

The use of the line number is not itself a bug. The line is a bucket; the lookup is by node identity:

```python
for j in range(len(ns)):
    if ns[j] is n:
        ...
return False
```

Consequently:

- Multiple statements on a single line are distinguished.
- Nodes sharing a decorator or source line are distinguished.
- A newly constructed node with the same line does not accidentally inherit an old mask.
- A statement not visited individually, such as one inside an opaque `try` or `for`, returns `False` from `id_dead`.
- A missing bit or missing line defaults to observed.

For example:

```python
# pystachy: dynamic-any
from typing import Any

def same(a: Any, b: Any) -> None:
    print(a is b)

def test(a: int) -> None:
    x = a; y = x; x = x + 0; same(y, a)

test(int("1000"))
```

**CPython:** `True`.

I expect the mask lookup itself to preserve that result.

The remaining issue is **reuse of a `FnBuild` across compilation attempts**. The new collections are initialized in `FnBuild`, but the shown `gen_id_live` does not clear them at entry.

If the same build object and original AST nodes are used for a second analysis:

- duplicate entries are appended;
- `gen_id_dead` returns the **first** matching entry;
- `idbit` may have been replaced with a different mapping;
- an early bailout can leave previous analysis state intact.

This would be dangerous for type-inference restart, template specialization, or a dry compilation that shares build state. It is harmless if every such attempt receives a fresh `FnBuild` or restores the complete state.

I cannot establish which is true from the supplied code. This is a specific lifecycle invariant to verify, not a demonstrated same-line defect.

I would make the analysis explicitly rebuild its own state or assert that the three collections are empty at entry.

## 7. Binding-count coverage and GC safety

### 7.1. Revision slot initialization

**Locations:** `dynamic.py:gen_lazy_fields`, `gen_lazy_on`; `variables.py:gen_store_name`.

Both new slots use:

```python
self.alloca("int", "")
```

The first rebinding executes a load of the revision slot before the increment. `lazy_on` also unconditionally loads both revision slots, including when the flag is false.

The generated IR must establish defined initial values. Raw LLVM `alloca` does not initialize memory.

A useful small test is:

```python
# pystachy: dynamic-any
from typing import Any

class P:
    def __init__(self, pos: int) -> None:
        self.pos = pos

def same(a: Any, b: Any) -> None:
    print(a is b)

def test(p: P) -> None:
    x = p.pos
    x = x + 0
    same(x, p.pos)

test(P(int("1000")))
```

**CPython:** `False`.

**Potential failure if the revisions are uninitialized:** `True`, or unstable optimized behavior.

The existing comment about the boolean alloca being initially false suggests the compiler has initialization infrastructure. I would check the actual integer slot IR before making this a defect report. Explicit zero initialization would make the invariant easier to audit.

### 7.2. Every rebinding path

Within the supplied `gen_store_name`, the revision increment is in the same position as the old flag clear. That is reassuring: ordinary local stores that previously invalidated sharing should still invalidate it, short of overflow.

The eligibility exclusions also eliminate many of the complicated paths:

| Path | What the supplied code establishes |
|---|---|
| Ordinary assignment | Increment in `gen_store_name` |
| Augmented assignment | Safe if its final store uses `gen_store_name` |
| `for` target | Excluded from lazy candidates by `odd` |
| `with` target | Excluded by `odd` |
| `del` | Excluded by `deleted` |
| Walrus | Excluded by `walrus_names` |
| Comprehension target | Excluded by `comp_vars` |
| Closure/nonlocal | Excluded by the existing checks |
| Tuple/starred unpacking | Must route element stores through the invalidation path |
| `except ... as` | Excluded by `gen_id_live`'s `other`; not visibly excluded by that same mechanism from lazy sharing |
| Match capture | Similarly excluded from identity bits, but lazy-candidate exclusion needs separate verification |

An important distinction: `other` in `gen_id_live` is a copy of `odd`. Adding an except target or match capture to `other` does **not** remove it from `names` in `gen_lazy_fields`.

Therefore, preventing an identity optimization for a name is not proof that its lazy sharing cannot survive a nonstandard rebinding.

A useful regression program for unpacking is:

```python
# pystachy: dynamic-any
from typing import Any

class P:
    def __init__(self, pos: int) -> None:
        self.pos = pos

def same(a: Any, b: Any) -> None:
    print(a is b, a == b)

def test(p: P) -> None:
    x = p.pos
    x, y = (x + 0, 1)
    same(x, p.pos)

test(P(int("1000")))
```

**CPython:** `False True`.

**Expected failure if unpacking bypasses invalidation while sharing remains active:** `True True`.

Such a bypass may already have been a problem with the previous flag representation. I would not attribute it to this PR unless an old-versus-new comparison confirms it.

### 7.3. Exceptions and partial stores

The revision increment occurs after the local store and `dyn_id_store`.

Any exception-capable operation between committing the local's new value and invalidating its old sharing must not leave a catchable path with inconsistent state.

The old implementation had essentially the same ordering, so this is mostly an existing invariant to check rather than a new regression. The new integer increment itself should not call code capable of throwing.

### 7.4. GC roots

I do not see a specific new dangling-pointer use in the supplied IR-generating fragments. The revision slots are scalar bookkeeping, not new heap references.

However, the following are necessary:

- A lazy field owner remains rooted through the eventual `lazy_resolve`.
- A field box is not replaced or collected while a logical alias still requires it.
- Quiet copies do not prematurely remove the last root of an identity whose lifetime remains observable.
- Materializing a box at a barrier does not leave unrooted intermediate pointers across any allocation-capable runtime call.

The third point is the lifetime issue in finding 1.2. Merely passing the existing GC stress suite is useful evidence but does not prove it, because the suite needs to retain and compare identity tokens across collection.

## 8. Assessment of the new tests

The new test is useful. It covers several cases that a less careful implementation would get wrong, particularly:

- conditional aliases;
- Boolean aliases;
- loop-carried aliases;
- an alias of a previous iteration's value;
- field read, arbitrary call, then identity comparison;
- float copies and rebinding.

The mutation-test result in the PR body is also meaningful evidence that the analysis is not simply declaring everything dead.

The missing categories I would add before merging are:

| Test | Required CPython result |
|---|---|
| Saved `id()` while a numeric-only alias remains live | No reuse |
| Cached integers under `+ 0`, `- 0`, unary negation | Canonical cached identities |
| `True + 0` | Not identical to `True` |
| Exact float `- 0.0` | Distinct object |
| Overridden arithmetic returning an operand, if supported | Original operand identity |
| Overridden comparison retaining an operand, if supported | Retained identity |
| Overridden sequence indexing, if supported | Original index identity |
| `len(field)` mutating a shared field to an equal number | Distinct field and local |
| Exception before an assignment commits | Old identity retained in handler |
| Tuple unpacking/rebinding of lazy local | Old sharing invalidated |
| Semicolon-separated assignments | Correct individual masks |
| Multiple compilation attempts using the same AST | Identical analysis results |
| Reduced-width generation wraparound | Sharing never resurrected |

I would compare each against both main and the PR, under JIT, AOT, and stress collection. For subtype and introspection cases, the first step is recording whether main accepts and correctly executes the program at all.

## Merge criteria

I would ask for the following before approval:

1. **Fix generation wraparound** and verify initialization of the new revision slots.
2. **Establish the runtime identity-lifetime invariant** needed by quiet copies and early moves, with an `id()`-reuse regression test.
3. **Prove builtin exactness or equivalent non-dispatching lowering** for all newly optimized numeric, sequence, and `len()` operations, including values entering through `Any`.
4. **Verify analysis-state isolation** across specialization, dry runs, and compilation restarts.
5. Add tests for the supported cases above, particularly equal-valued field replacement across `len()`.

The backward dataflow itself is a promising optimization. I would retain its conservative treatment of opaque control flow and its distinction between observing an object and propagating an alias. The main work remaining is establishing that the runtime and typing invariants actually justify dropping the boxes that the analysis identifies.