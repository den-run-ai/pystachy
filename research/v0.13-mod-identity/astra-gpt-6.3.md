## Review verdict

**I would not sign off on the absolute “never change a correctly compiled program into an incorrect one” guarantee yet.** The remainder predicate itself looks correct for non-cached, exact integers. The more interesting risks are in identity propagation, particularly where an identity is materialized after another expression has run.

There is also a concrete observable regression resulting from the interaction with the acknowledged typed-`divmod` deviation.

I reviewed the supplied diff and tests statically against CPython 3.13 semantics. I have not run Pystachy or inspected the implementations of compiler helpers omitted from the diff. Below, I distinguish conclusions derivable from the supplied material from suspected defects requiring execution or inspection of those helpers.

---

## 1. Findings supported by the diff and supplied tests

### P1 — Fixing `%` without fixing typed `divmod()` breaks an existing observable equivalence

**Location:** `expressions.py:gen_arith` around line 6117, together with the existing typed fixed-tuple identity loss documented in `dynany_identity_divmod.py`.

This is a consequence of the documented deviation, rather than a second independent implementation defect. However, it matters under your stronger ground rule.

```python
# pystachy: dynamic-any
from typing import Any


def check(x: int, m: int) -> None:
    original: Any = x
    remainder: Any = x % m
    pair_remainder: Any = divmod(x, m)[1]
    print((remainder is original) == (pair_remainder is original))


check(int("10000000000"), 1 << 50)
```

**CPython 3.13:**

```text
True
```

**Expected Pystachy behavior, based on the PR description and deviation test:**

| Implementation | `%` keeps `x` | Typed `divmod` keeps `x` | Printed result |
|---|---:|---:|---:|
| CPython 3.13 | True | True | True |
| Main | False | False | True |
| PR | True | False | False |

This is a real observable difference predicted by the two behaviors already documented in the PR. Main gets the final answer right through cancellation of two errors.

The distinction is important: if the project's compatibility rule explicitly excludes programs observing a documented deviation, this is not independently blocking. Under the literal ground rule in the review request, however, it is a regression.

**Recommendation:** Preserve the remainder's identity through typed `divmod` extraction, or reject affected identity-sensitive uses until fixed-tuple provenance is supported. Merely documenting the gap does not satisfy the stronger guarantee.

### P3 — The predicate is not literally an `is` predicate for cached integers

**Locations:**

- `runtime.py:int_mod_keeps`
- `runtime.py:pys_big_mod_keeps`
- `analysis.py:short_modulus`
- `expressions.py:mod_identity`

The comments saying a short modulus means the result is *never* `x` itself are too strong.

```python
# pystachy: dynamic-any
from typing import Any

x: Any = int("5")
z: Any = int("0")
print(x % 7 is x)
print(divmod(x, 7)[1] is x)
print(z % -1 is z)
```

**CPython 3.13:**

```text
True
True
True
```

The mask predicate returns false for all three. CPython nevertheless produces the same objects because of its small-int cache.

There is also a zero special case: zero has zero digits, not one. `long_rem` can take its early-return path for zero even when the divisor has only one digit.

**Expected Pystachy behavior:** Correct, provided ordinary integer boxing canonicalizes cached integers, as the supplied grid-test results strongly suggest.

This is a documentation/proof issue, not evidence of a silent wrong result. The correct contract is closer to:

> Does this operation need to preserve the left operand's identity explicitly, rather than relying on normal result boxing?

That distinction matters when this helper is reused elsewhere.

---

## 2. The integer predicate

### CPython 3.13's actual decision

Let \(B=2^{30}\), and let \(d(v)\) be the number of base-\(B\) digits in \(|v|\), with \(d(0)=0\).

The relevant functions in `Objects/longobject.c` are `fast_mod`, `long_rem`, `l_mod`, `long_divrem`, and `l_divmod`.

For exact, non-cached integers and nonzero `m`:

1. If both operands have exactly one digit, `l_mod` uses `fast_mod`. This produces a numeric result, not an explicit reference to `x`.
2. Otherwise, `long_rem` takes its operand-preserving shortcut when:

   ```python
   dx < dm or (dx == dm and top_x < top_m)
   ```

   The second part compares **only the most significant digit**.

3. When that shortcut returns a nonzero remainder whose sign differs from the divisor's, `l_mod` adds the divisor, producing a different object and value.
4. Otherwise the original exact integer object survives.

The corresponding `long_divrem` shortcut has the same relevant magnitude condition. When the operand survives the sign adjustment, the quotient is zero. Consequently, the new dynamic shortcut returning `(0, a)` is numerically justified.

In particular, the test is **not** equivalent to:

```python
abs(x) < abs(m)
```

For instance:

```python
x = int("2147483648")
m = int("2147483653")
```

Both have top digit 2. The result is numerically `x`, but CPython does not preserve its object.

### The 64-bit mask is correct

The PR computes the equivalent of:

```python
if abs(m) >= 1 << 60:
    threshold = abs(m) & -(1 << 60)
else:
    threshold = abs(m) & -(1 << 30)
```

That gives:

| Magnitude of `m` | Digit count | Preservation threshold |
|---|---:|---:|
| `0` | 0 | 0 |
| `1 .. 2**30 - 1` | 1 | 0 |
| `2**30 .. 2**60 - 1` | 2 | `floor(abs(m) / 2**30) * 2**30` |
| `2**60 .. 2**63` | 3 | `floor(abs(m) / 2**60) * 2**60` |

This implements the digit-count/top-digit comparison exactly, apart from the cached-zero distinction above.

The unsigned sign normalization also works:

```python
ux = (-x) mod 2**64 if m < 0 else x
um = (-m) mod 2**64 if m < 0 else m
```

For nonzero, same-sign operands, `ux` is the desired magnitude. For opposite-sign operands, its unsigned representation is at least \(2^{63}\), and the threshold cannot exceed \(2^{63}\). The strict unsigned comparison therefore fails.

That includes the awkward `INT64_MIN` cases.

### Boundary table

Identity below means CPython object identity, assuming the operands were constructed at runtime rather than constant-folded.

| `x` | `m` | `x % m is x` | Explanation |
|---:|---:|:---:|---|
| 1000 | 2000 | False | Both one digit |
| 1000 | `2**30` | True | Fewer digits |
| `2**30` | `2**30 + 1` | False | Same top digit |
| `2**30` | `2**31` | True | Smaller top digit |
| `2**60 - 1` | `2**60` | True | Fewer digits |
| `2**60` | `2**60 + 1` | False | Same top digit |
| `2**60` | `2**61` | True | Smaller top digit |
| `-1000` | `-2**40` | True | Both negative |
| `-1000` | `2**40` | False | Sign correction |
| `1000` | `-2**40` | False | Sign correction |
| `-2**63` | `-2**63` | False | Exact division |
| `-2**63` | `-1` | False | Zero remainder |
| `-2**63 + 1` | `-2**63` | True | Top digit 7 versus 8 |
| `2**63 - 1` | `-2**63` | False | Opposite signs |
| 0 | 1 | True | Cached zero |
| 5 | 7 | True | Cached five |
| 257 | 1000 | False | One-digit result outside cache |

I find no mathematical counterexample to either `mod_identity` or `int_mod_keeps` for non-cached exact 64-bit integers.

### `python-int` predicate

`pys_big_mod_keeps` also looks correct under the representation invariant stated in its comment: a non-null high pointer represents an integer outside the signed 64-bit range, and the Mpz digits are normalized base-\(2^{30}\) digits.

In particular:

- The all-narrow case delegates to the correct unsigned implementation.
- A genuinely wide operand has at least three digits.
- Consequently, the omitted two-one-digit special case cannot occur on the wide path.
- Comparing digit counts and then just the most significant digit is correct.
- `big_digit`'s narrow implementation uses logical shifts and wrapping negation, correctly handling `INT64_MIN`.
- An illegal digit index of `-1` cannot arise under that representation invariant.

The two assumptions I would verify in the runtime are that `zn()` is an absolute digit count and that non-null high representations are canonicalized before reaching this helper. The supplied successful wide tests are evidence for both.

### Remaining arithmetic safety test: `INT64_MIN % -1`

Both the value computation and predicate construction deserve a test here.

```python
# pystachy: dynamic-any
from typing import Any

x = int("-9223372036854775808")
m = int("-1")
a: Any = x
b: Any = m
print(x % m, a % b)
```

**CPython 3.13:**

```text
0 0
```

The new predicate does not incorrectly preserve `x`, but the grid explicitly skips this pair. The underlying remainder implementation must avoid LLVM signed-remainder overflow behavior.

Separately, `expressions.py:mod_identity` emits ordinary scalar subtraction for `0 - x` and `0 - m`, whereas the runtime implementation explicitly uses wrapping subtraction. Check that `self.scalar("sub", ...)` emits `sub i64`, **not** `sub nsw i64`, here. An `nsw` subtraction involving `INT64_MIN` can generate LLVM poison.

Neither is a demonstrated PR defect from the supplied code. The former may be an existing arithmetic limitation; the latter is a specific IR-generation condition to verify.

One further test correction: the comment `"three digits below four"` for `10000000000` and `1125899906842624` is wrong. These are **both two-digit integers**, with different top digits.

---

## 3. Bool, float, subclasses, and dynamic dispatch

The new dynamic shortcut is reasonable provided `dnum` means integer-or-bool, as the surrounding `dyn_big_binop`/`dyn_intop` dispatch suggests.

| Operation | Required CPython behavior |
|---|---|
| `True % 2` | Exact `int` 1, not `True` |
| `True % (1 << 40)` | Exact `int` 1, not `True` |
| `x % True` | Exact `int` 0 |
| `x % False` | `ZeroDivisionError` |
| `x % float_modulus` | `float`, never the integer operand |
| `float_x % integer_modulus` | Fresh `float`, even when numerically equal |
| `divmod(float_x, m)[1]` | Fresh `float` |
| Exact integer `x %= m` | Same identity rule as `%` |
| Inherited integer subclass `%` | Exact `int` result rather than the subclass instance |

`ka == 2` correctly excludes a dynamic bool left operand, assuming the documented runtime kind representation. Using `ka == 2` without explicitly testing `kb` is safe only because the surrounding integer dispatch excludes floats and arbitrary objects.

`big_mod_identity` explicitly excludes bool left operands. The narrow version relies on the preceding arithmetic conversions; the supplied typed bool test provides some coverage.

### Recommended additional dispatch test

The existing test uses a dynamic **integer** with a float modulus. It does not exercise an actual dynamic float left operand whose numerically unchanged result must nevertheless be fresh.

```python
# pystachy: dynamic-any
from typing import Any

x: Any = float("1000.25")
m: Any = 1 << 40
r = x % m
q, d = divmod(x, m)
y = x
y %= m
print(r == x, r is x, d is x, y is x)

b: Any = True
print(type(b % m).__name__, b % m is b)
print(type(m % b).__name__, m % b)
```

**CPython 3.13:**

```text
True False False False
int False
int 0
```

**Failure to look for:** An incorrect `True` identity, or an integer result from the float operations.

**Location:** `runtime.py:dyn_binop`, especially the dispatch before the new shortcut.

No defect is evident here if the existing `dnum` contract is as expected.

### Integer subclasses need a separate dispatch test

```python
# pystachy: dynamic-any
from typing import Any


class I(int):
    pass


x: Any = I(1000)
m: Any = 1 << 40
r = x % m
print(type(r).__name__, r is x, r == x)
print(type(range(x).stop).__name__, range(x).stop is x)
```

**CPython 3.13:**

```text
int False True
int False
```

CPython's operand-returning shortcut uses the equivalent of `long_long(a)`, which preserves an **exact** `int`, but converts an integer subclass into an exact integer.

Similarly, `PyNumber_Index` does not preserve the subclass instance as the range argument.

**Expected Pystachy failure if the exactness invariant is broken:** `True` in either identity position, or a subclass result.

**Locations:** `runtime.py:dyn_binop`, `dynamic.py:gen_dyn_index`, and the existing built-in-subclass dispatch.

This is a conditional concern. If Pystachy rejects integer subclasses in this configuration, rejection is acceptable. If it supports them, the integer fast path must not bypass overridden `__mod__`, `__rmod__`, `__divmod__`, or `__imod__` methods.

---

## 4. Identity propagation and evaluation order — highest-priority unverified risks

### P1 candidate — A delayed identity slot can refer to a different object after evaluating the RHS

**Locations:**

- `expressions.py:gen_expr_now`
- `expressions.py:mod_identity`, specifically:

  ```python
  same = x if x.lit else Val(r.v, r.t).identity(x)
  ```

- `bigints.py:big_mod_identity`
- `statements.py:gen_augassign`
- `statements.py:gen_range_vals`

The essential question is whether `Val.idslot` denotes a stable identity captured at the time the operand is evaluated, or a mutable location that may be read later.

The new implementation evaluates the left operand, then evaluates the right operand, computes the numeric remainder, and only then constructs the identity conditional.

That is correct only if the old operand's identity remains recoverable.

```python
# pystachy: dynamic-any
from typing import Any


class Box:
    def __init__(self) -> None:
        self.v = int("1000")


def replace(b: Box) -> int:
    b.v = int("2000")
    return 1 << 40


b = Box()
old: Any = b.v
r: Any = b.v % replace(b)
print(r, r is old, r is b.v, b.v)

b = Box()
old = b.v
b.v %= replace(b)
print(b.v, b.v is old)

b = Box()
old = b.v
s = range(b.v, replace(b))
print(s.start, s.start is old, b.v)
```

**CPython 3.13:**

```text
1000 True False 2000
1000 True
1000 True 2000
```

**Possible Pystachy failure:**

- The remainder is numerically 1000 but does not retain `old`.
- The remainder accidentally carries the identity of 2000.
- A mismatched payload and identity box makes later boxing produce the wrong numeric value.
- The augmented assignment stores a fresh or incorrect box.
- The constructed range captures the replacement object's identity.

This is especially worth checking because the new `range_vals` deliberately retains whole `Val`s across evaluation of every other argument, whereas the old path discarded their identities.

The PR's existing field tests do not mutate the field during operand evaluation.

I cannot establish the failure without seeing `read`, `getfield`, `Val.identity`, and the box-materialization helpers. If they snapshot the relevant identity before the RHS runs, this is safe.

I would also run this test with `python-int` and with allocation pressure inside `replace`.

### P1 candidate — A literal returned through a closed numeric function may still lose its identity

**Locations:**

- `analysis.py:numeric_aliases`
- `analysis.py:numeric_return_names`
- `expressions.py:keeps_operand`
- `expressions.py:mod_identity`
- The closed numeric-function return ABI associated with #1992.

There is a conspicuous hole in the new return test:

```python
k: Any = rem_left(m)
print("  left", k == 10000000000)
```

This checks equality, not identity.

A literal is not necessarily a fresh number. A CPython code object's integer constant is the same object on repeated execution of the corresponding instruction.

```python
# pystachy: dynamic-any
from typing import Any


def literal_rem(m: int) -> int:
    return 10000000000 % m


m = 1 << 50
a: Any = literal_rem(m)
b: Any = literal_rem(m)
print(a is b)
```

**CPython 3.13:**

```text
True
```

This is not a constant-folding artifact: `m` is a parameter, so the modulo operation occurs at runtime.

**Possible Pystachy failure:**

```text
False
```

The new `numeric_aliases` correctly walks to the left operand, but a literal contributes no name to the alias set. Meanwhile, `keeps_operand` explicitly classifies literals as not reading an existing object.

That is sufficient if literal identity is independently preserved through the return ABI. It is insufficient if the proof concludes that a function returning no parameter aliases can always return a payload without object provenance.

This is a high-value missing differential test, not a demonstrated defect.

### P1 candidate — Inherited `scalar_reads` can still suppress a required left identity

**Location:** `expressions.py:gen_expr_now`, around lines 1357–1390.

This assignment deserves close inspection:

```python
scalar_fn.build.scalar_reads = scalar_held if left_kept else tree
```

It restores the incoming mode for a potentially retained left operand. It does **not** unconditionally turn off scalar reads.

That is valid if every enclosing expression that sets `scalar_reads=True` guarantees that no nested operation can expose an intermediate object through a store, alias, or escape.

That guarantee cannot be established from this diff.

A useful adversarial case is a walrus expression that stores the remainder while its enclosing arithmetic expression uses only the scalar value.

```python
# pystachy: dynamic-any
from typing import Any


def check(x: int, m: int) -> None:
    original: Any = x
    n = (saved := x % m) + 1
    result: Any = saved
    print(n, result is original)


check(int("1000"), 1 << 40)
```

**CPython 3.13:**

```text
1001 True
```

**Possible Pystachy failure:**

```text
1001 False
```

This depends on whether `scalar_read_value` recognizes the enclosing expression as scalar-only, and whether walrus lowering resets scalar mode at the store.

The same principle applies to an inner call whose value is preserved through `%`:

```python
# pystachy: dynamic-any
from typing import Any


def echo(x: int) -> int:
    return x


def nested(x: int, m: int) -> int:
    return (echo(x) % m) % m


x = int("1000")
a: Any = x
b: Any = nested(x, 1 << 40)
print(a is b)
```

**CPython 3.13:**

```text
True
```

**Possible Pystachy failure:** `False`, if the left call is still compiled using a quiet numeric ABI.

The direct `idquiet` exclusion for `j == 0` looks correct. What remains to verify is inherited quiet state and transitive alias closure through enclosing calls and stores.

---

## 5. Phi joins, union proofs, and GC

### P1 candidate — The promoting-int path does not use the narrow path's union-proof workaround

**Locations:**

- `expressions.py:mod_identity`
- `bigints.py:big_mod_identity`, particularly:

  ```python
  self.incoming(ph, x.v, kept)
  ```

The narrow implementation explicitly documents why it does not feed the original payload through the conditional:

> x may be a union's payload whose tag proof stops at the join

It instead uses the numeric remainder carrying `x`'s identity.

The wide implementation feeds `x.v` itself into the phi. That is precisely the asymmetry I would investigate first in the union and GC code.

The supplied union test does not enable `python-int`, and neither of the promoting-int tests uses a narrowed closed union.

```python
# pystachy: dynamic-any
# pystachy: python-int
from typing import Any


def check(x: int | str, m: int) -> None:
    if isinstance(x, str):
        return
    original: Any = x
    r: Any = x % m
    print(r is original, r == original)


check(int("1180591620717411303424"),
      int("1208925819614629174706176"))
check(int("1180591620717411303425"),
      int("1180591620717411303429"))
```

**CPython 3.13:**

```text
True True
False True
```

**Possible Pystachy failure:**

- Union-tag proof or IR verification failure.
- Loss of identity on the retained arm.
- Incorrect pointer liveness if a wide union payload crosses a join without its required root.

There is an important distinction here: **an LLVM phi using a value from a properly dominated predecessor is not inherently invalid.** The concern is Pystachy's additional union-tag and GC invariants. The narrow implementation's own comment suggests those invariants are significant.

If the same restriction applies to promoting integers, use the already computed `r` payload on both arms and merge only the identity metadata, or establish an explicit proof/root for the retained wide value.

### GC assessment

I do not see an unconditional GC-safety defect in the new runtime helper itself.

`pys_big_mod_keeps`:

- Reads existing digit storage.
- Does not allocate.
- Does not return an interior pointer.
- Is declared without allocating or raising effects in `specs.py`.

That is consistent with a no-safepoint predicate.

The potentially problematic operations are elsewhere:

1. `big_arith` may allocate before `pys_big_mod_keeps` later reads `x` and `m`.
2. `numeric_phi` may need to materialize identity boxes on predecessor edges.
3. `dyn_pair(pys_dyn_int(0), a)` must keep `a` rooted while constructing the pair.
4. `range()` allocates its object after argument evaluation but before passing the saved argument identities into `__init__`.

All of these are safe if the compiler's normal root-liveness machinery sees the new dependencies. The reported GC-stress runs are meaningful evidence, but they do not directly exercise the mutation and narrowed-wide-union cases above.

For IR review, I would specifically verify that:

- An existing identity pointer remains rooted across any allocation used to box the other phi arm.
- The fresh arm cannot inherit the retained operand's box.
- A null/lazy box on one predecessor does not cause a stale box from the other predecessor to be reused.
- The wide `hi` pointers remain live across `big_arith` and any subsequent box construction.
- A box reachable only through a mutable field is captured before a potentially allocating RHS changes that field.

No crash or use-after-collection is demonstrated by the supplied material.

---

## 6. `range()` — CPython keeps more and less than the obvious rule

There are two distinct questions: ownership of the range's argument objects, and ownership of objects produced by subsequent range operations.

### CPython 3.13 behavior

For ordinary, non-cached, exact integers, on a 64-bit platform:

| Expression | Identity behavior |
|---|---|
| `range(x).stop` | Preserves `x` |
| `range(x, y).start` | Preserves `x` |
| `range(x, y).stop` | Preserves `y` |
| `range(x, y, s).step` | Preserves `s` |
| `range(True).stop` | Exact integer 1, not `True` |
| `range(indexable).stop` | Preserves an exact integer returned by `__index__` |
| `len(range(x))` | Produces a length integer, not the argument object |
| `range(x, x + 1)[0]` | Computes a new integer |
| `next(iter(range(x, x + 1)))` | New integer on the ordinary fast iterator |
| `next(reversed(range(x, x + 1)))` | New integer on the ordinary fast iterator |
| `r[:]` | Computes a new range and its derived argument values |
| `range` iterator using CPython's long-range fallback | **Can preserve the original start object on the first iteration** |

Cached small integers are exceptions to the apparent freshness of ordinary arithmetic and iterator results.

The relevant implementation is `Objects/rangeobject.c`: `range_from_array`, `compute_range_length`, `compute_item`, `compute_slice`, `range_iter`, `rangeiter_next`, and `longrangeiter_next`.

### P1 candidate — Preserving constructor arguments may leak identity into ordinary iteration

**Locations:** `builtins.py:gen_builtin` around line 561 and the existing implementation of `RANGEC` iteration, indexing, slicing, and reversal, which is not supplied.

Previously, constructor arguments lost identity. If the range implementation subsequently returns or yields its stored start field directly, the loss of identity at construction may have been masking a downstream error.

Now that the fields retain their boxes, this can become a regression.

```python
# pystachy: dynamic-any
from typing import Any

x = int("1000")
y = int("2000")
a: Any = x
b: Any = y
r = range(x, y, x)

print(r.start is a, r.stop is b, r.step is a)

first: Any = next(iter(r))
item: Any = r[0]
back: Any = next(reversed(r))
length: Any = len(range(x))
print(first is a, item is a, back is a, length is a)

s = r[:]
print(s.start is a, s.stop is b, s.step is a)
```

**CPython 3.13:**

```text
True True True
False False False False
False False False
```

**Possible Pystachy failure:** A `True` in the second or third line because the implementation forwards an original argument's box instead of computing a new result.

For example, a range iterator implemented conceptually as:

```python
current = self.start
while ...:
    yield current
    current += self.step
```

would require special attention if `yield current` preserves `current`'s numeric identity.

This is particularly important under the ground rule: a previously correct `False` for the first ordinary iteration item could become `True` solely because the constructor now receives the original object's identity.

The supplied range test exercises construction but none of these downstream consumers.

### Important CPython exception: the long-range iterator

It is not generally true that CPython always produces a fresh integer for the first range item.

The ordinary range iterator stores C integers and creates Python integers as it advances. The long-range iterator, by contrast, maintains Python integer objects. Its initial `start` references the range's stored start object, and its first successful `next()` returns that object.

This can be exercised even with arguments individually fitting in signed 64 bits, when the range length exceeds `LONG_MAX`.

```python
# pystachy: dynamic-any
from typing import Any

x = int("1000")
a: Any = x
r = range(x, -9223372036854775808, -1)

first: Any = next(iter(r))
item: Any = r[0]
print(first is a, item is a)
```

**CPython 3.13 on a platform with 64-bit C `long`:**

```text
True False
```

The range's mathematical length is greater than `LONG_MAX`, so CPython uses its long-range iterator. Indexing still computes a result through `compute_item`.

A more direct arbitrary-precision example is:

```python
# pystachy: dynamic-any
# pystachy: python-int
from typing import Any

x = int("1180591620717411303424")
a: Any = x
r = range(x, x + 1)

first: Any = next(iter(r))
item: Any = r[0]
print(r.start is a, first is a, item is a)
```

**CPython 3.13:**

```text
True True False
```

**Expected Pystachy risk:** Failure to preserve the first item, incorrect narrowing, overflow, or rejection of a wide range.

In this diff, `gen_range_vals` still converts to `"int"` and calls `dyn_index` without `wide=True`. Consequently, the PR does not establish support for arbitrary-precision range arguments. If such arguments are unsupported, rejection is preferable to silently narrowing them.

This limitation appears at least partly pre-existing, rather than a new defect introduced by the identity change.

### Dynamic `__index__` result identity

The new `keep=True` parameter is a sensible change. It should preserve the exact integer returned through the index protocol, not just a direct dynamic integer.

```python
# pystachy: dynamic-any
from typing import Any


class Index:
    def __init__(self, x: int) -> None:
        self.x = x

    def __index__(self) -> int:
        return self.x


x = int("1000")
original: Any = x
arg: Any = Index(x)
print(range(arg).stop is original)
```

**CPython 3.13:**

```text
True
```

**Possible Pystachy failure:** `False` if the index dispatcher or unboxing step drops the returned integer's box before `numeric_phi`.

**Location:** `dynamic.py:gen_dyn_index` and the existing `index_value` dispatcher.

The new `numeric_phi` only helps if `number` still contains the original object's provenance.

### Evaluation order

The refactoring preserves the important structure:

```python
vals = [self.expr(a, "int") for a in args]
for v in vals:
    ...
```

All argument expressions are evaluated before index conversion starts. That is correct.

The subtle remaining issue is the lifetime of identities attached to those saved values, as in the earlier field-mutation example. Retaining a `Val` is not necessarily equivalent to retaining the object it identified when originally evaluated.

---

## 7. What I would require before merging

In priority order:

| Priority | Check | Why |
|---|---|---|
| P1 | Decide whether the typed-`divmod` equivalence regression is acceptable | Observable regression under the stated ground rule |
| P1 | Mutating RHS for `%`, `%=`, and later `range` arguments | Can expose stale identity slots or payload/box mismatches |
| P1 | Ordinary range iteration, indexing, reversal, slicing, and length | Constructor box preservation can newly leak into downstream operations |
| P1 | `python-int` narrowed-union modulo under GC stress | Wide implementation does not use the narrow union-proof workaround |
| P1 | Repeated calls to a literal-returning remainder function | Existing test checks equality only |
| P1 | Nested retained calls and stored intermediate remainder | Tests inherited scalar/quiet state and #1992 closure |
| P2 | Dynamic float left operand and integer subclasses | Exact-type dispatch coverage |
| P2 | Dynamic `__index__` returning an existing integer | Tests the new `keep=True` path beyond direct integers |
| P2 | `INT64_MIN % -1` and generated subtraction flags | Arithmetic and LLVM poison safety |
| P2 | Long-range iterator fallback | CPython explicitly differs from ordinary iteration |
| P3 | Correct cache-related predicate comments and digit-count test comment | Prevents incorrect future reasoning |

**Bottom line:** The digit-based optimization is well reasoned. I would not replace it with a simpler magnitude comparison, and I do not see an incorrect threshold, sign test, or three-digit boundary in the supplied implementation. The main remaining correctness questions are whether the compiler preserves the identity of the object that was actually evaluated, rather than its later storage location, and whether newly preserved identities escape through operations where CPython would construct a different object. Those are the areas the current differential tests cover least thoroughly.