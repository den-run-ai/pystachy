# Design review: quiet bindings (#2115)

**Recommendation: approve the direction, but not Q1–Q3 as written.** There are identity leaks even with exact builtin integers, without subclasses, reflection, dynamic dispatch, or `Any`. The most important are `range()` retaining its arguments and CPython integer remainder sometimes returning its operand.

The greatest-fixpoint approach is reasonable. The main problem is the specification of the edges and sinks in that fixpoint, not the choice of fixpoint algorithm.

I would start with a narrower, layout-preserving optimization, measure the remaining cost, and introduce quiet fields under a substantially stricter proof if still necessary.

One qualification throughout: the counterexamples below describe CPython semantics. I do not have the full Pystachy frontend, runtime, or supported-feature matrix. Where a feature is already rejected by Pystachy, its counterexample is a future-proofing requirement rather than a demonstrated regression on a currently accepted program. The exact-builtin counterexamples are worth checking first.

---

## 1. Soundness

### 1.1 Q1: Arithmetic does not always break identity provenance

**Blocking issue.**

CPython integer remainder can return the dividend itself. In particular, there is a path in CPython 3.13's `long_rem` in `Objects/longobject.c` for a dividend whose absolute value is smaller than the divisor's. For an exact integer, the operation used on that path can return another reference to the same object.

```python
def observe(x: int) -> bool:
    a = x % (1 << 50)
    b = x % (1 << 50)
    return a is b

print(observe(int("10000000000")))  # True on CPython
```

The values deliberately exceed the small-integer cache and avoid the single-digit remainder fast path.

Under Q1, both reads of `x` are operands of arithmetic with numeric operands. Neither `a` nor `b` is considered an alias of `x` by `numeric_aliases`.

But both results can be the original `x`.

This also affects a field:

```python
class C:
    def __init__(self, x: int):
        self.f = x

    def observe(self) -> bool:
        a = self.f % (1 << 50)
        b = self.f % (1 << 50)
        return a is b

def main() -> None:
    c = C(int("10000000000"))
    print(c.observe())

main()
```

No receiver escape is necessary.

**Minimal rule change:** `%` on integers must propagate potential identity from its left operand to its result. Alternatively, disallow `%` as a scalar use in v1.

More generally, replace:

> Arithmetic breaks provenance.

with:

> An operator breaks provenance only when the compiler has established that its result cannot preserve an operand's observable identity, for every supported operand representation and execution path.

Audit the actual CPython 3.13 operations **and** Pystachy's corresponding lowering. Do not derive this property from the fact that an operation is mathematically arithmetic.

This deserves a separate audit of #1992, too. Its documented assumption that arithmetic breaks provenance has the same potential hole. Whether this is already a miscompilation depends on the existing lowering.

### 1.2 Q1: `range()` is a retaining operation, not a scalar sink

**Blocking issue.**

```python
def observe(x: int) -> bool:
    a = range(x)
    b = range(x)
    return a.stop is b.stop

print(observe(int("1000000")))  # True
```

Similarly:

```python
def observe(x: int) -> bool:
    return range(x, x + 10).start is range(x, x + 20).start
```

CPython's range constructor obtains index objects using `PyNumber_Index` and retains them as the range's `start`, `stop`, and `step`. For an exact integer, obtaining the index can preserve the object.

The problem is not merely that the constructor accepts a user-defined `__index__`. **The builtin range itself is an identity carrier.**

The proposed alias analysis does not follow that carrier.

**Minimal rule change:** remove `range()` from the scalar whitelist.

A narrower special case can be added for a directly consumed `for ... in range(...)` if its lowering is separately proven safe. Even then, consider the distinction between CPython's machine-integer range iterator and its long-integer iterator; do not assume that iteration always creates fresh integer objects.

### 1.3 Q1: Annotation-based numeric classification is not enough

An annotation is safe evidence only if Pystachy enforces the corresponding runtime invariant.

```python
seen: list[object] = []

class Sneaky(int):
    def __radd__(self, other):
        seen.append(other)
        return 0

def consume(x: int, y: int) -> None:
    x + y
    x + y

consume(int("1000000"), Sneaky(1))
print(seen[0] is seen[1])  # True
```

Here `y` really is an instance of `int`. This is not an annotation violation in ordinary Python typing.

The same applies to comparisons:

```python
seen: list[object] = []

class Probe(int):
    def __gt__(self, other):
        seen.append(other)
        return NotImplemented

def consume(x: int, y: int) -> None:
    x < y
    x < y

consume(int("1000000"), Probe(2000000))
print(seen[0] is seen[1])  # True
```

Returning `NotImplemented` is significant: the final comparison may be an entirely ordinary boolean result even though an earlier dispatch already observed the operand.

This affects:

- Reflected binary operations.
- Rich comparisons, including equality.
- In-place operations and their fallback paths.
- Numeric conversions.
- Truth testing of non-exact numbers.

**Minimal rule change:** require proven exact builtin operands, or an equivalent compiler-enforced representation invariant ruling out user dispatch. Do not infer exactness merely from `int` and `float` annotations.

If Pystachy currently guarantees that a typed numeric operand can never contain a subclass or dynamically dispatched object, document that as a premise of the proof and test all entry boundaries that establish it.

### 1.4 Q1: `bool` is a separate representation concern

Even where identity itself is uninteresting, dropping a box must not discard information required to reproduce the value's Python type.

```python
def show(x: int) -> None:
    print(x)
    print(f"{x}")

show(True)
```

CPython prints:

```text
True
True
```

A representation that retains only the integer payload `1` is insufficient for these operations.

This isn't necessarily a bug in the proposed implementation: Pystachy might already preserve the distinction independently of identity boxes. But the proof must establish that.

The same concern applies to numeric unions and any representation where an existing companion contains information other than identity.

**Minimal rule change:** quietness permits dropping identity metadata only. It must not implicitly authorize dropping a type tag, subtype representation, initialization state, or other semantic information.

For v1, limiting quiet numeric values to proven exact `int` and exact `float` would simplify this substantially.

### 1.5 Q1: Builtin indexing is safe only for exact builtin receivers

```python
seen: list[object] = []

class Spy(list):
    def __getitem__(self, key):
        seen.append(key)
        return 0

def consume(xs: list[int], x: int) -> None:
    xs[x]
    xs[x]

consume(Spy(), int("1000000"))
print(seen[0] is seen[1])  # True
```

For slice bounds the issue is even clearer:

```python
class Spy(list):
    def __getitem__(self, key):
        seen.append(key.start)
        return 0

def consume(xs: list[int], x: int) -> None:
    xs[x:]
    xs[x:]
```

The constructed slice retains the bound.

The same issue applies to subclasses of `bytes` and `str` if supported.

Conversely, for an exact builtin list, bytes, or string, with an exact builtin integer index, ordinary indexing consumes the numeric index without exposing its object. That is a reasonable scalar operation.

`__index__` on a user-defined index is another dispatch boundary. An integer annotation alone does not establish that no relevant protocol can run.

**Minimal rule change:** require exact supported builtin sequence lowering and an exact supported index representation. Do not whitelist slice construction independently of its consumer.

### 1.6 Q1: `int()` and `float()` require both alias and dispatch rules

The existing `numeric_aliases` is right to treat these as potential aliases:

```python
def observe(x: int) -> bool:
    return int(x) is x

print(observe(int("1000000")))  # True
```

Likewise `float(x)` for an exact float and unary `+` for exact numeric objects.

But the conversion can also call user code:

```python
seen: list[object] = []

class Probe(int):
    def __int__(self):
        seen.append(self)
        return 1

def consume(x: int) -> None:
    int(x)
    int(x)

consume(Probe(1000000))
print(seen[0] is seen[1])  # True
```

**Minimal rule change:**

- Require a proven builtin conversion and supported exact input types.
- Track identity-preserving conversions as alias edges.
- Treat conversion involving potential user dispatch as an observer.
- Reject shadowed, rebound, or otherwise unresolved builtin names from the optimization.

The same applies to `len`, `range`, and `print`. Their spelling is not their resolution.

### 1.7 Q1: `print()` and f-strings are not universally scalar

There are several different cases here.

#### Ordinary builtin printing of exact integers and floats

For a real builtin `print(x)` with an exact builtin number, ordinary formatting passes text to the stream's `write` method, not the numeric object itself. Replacing `sys.stdout` does not, by itself, expose the original number through `write`'s argument.

That narrow case can be defensible.

#### User-defined formatting

```python
seen: list[object] = []

class Probe(int):
    def __format__(self, spec):
        seen.append(self)
        return "number"

def consume(x: int) -> None:
    f"{x}"
    f"{x}"

consume(Probe(1000000))
print(seen[0] is seen[1])  # True
```

Printing also permits user-defined string conversion.

#### Keyword arguments to print

`print`'s arguments do not all have the same semantics. For example, `file=` is not a scalar numeric argument:

```python
def expose(x: int):
    try:
        print("hello", file=x)
    except AttributeError as exc:
        return exc.obj
```

On CPython the failed lookup of `write` can expose the original object through the exception.

#### Frame inspection

A replaced stream can also inspect the caller's frame if that facility is available. This is a broader problem than printing, discussed below.

**Minimal rule change:** exclude printing and f-strings in v1. If later admitted, whitelist only specific resolved formatting operations, exact supported numeric types, and narrowly specified argument positions.

Do not classify an entire call expression as scalar merely because its callee is `print`.

### 1.8 Q1: Exceptions are possible identity carriers

Ordinary builtin indexing errors do not generally retain the original index object. For example, a builtin list's out-of-range `IndexError` normally contains an error message, not the offending index.

That is different from an operation that constructs an exception from the value:

```python
def fail(x: int) -> None:
    raise IndexError(x)
```

Or:

```python
import json

def fail(x: int) -> None:
    raise json.JSONDecodeError("bad input", "", x)
```

Those are ordinary object escapes. The `.pos` attribute of the latter is an observer-accessible binding.

User-defined operators can also preserve an operand by throwing:

```python
class Probe:
    def __radd__(self, other):
        raise ValueError(other)
```

**Minimal rule change:** an operation is scalar only if its normal **and exceptional** semantics do not expose the candidate's object.

In particular, the proposed conclusion about the JSON parser must be verified through the entire error path. If `at` is ever passed unchanged into an exception's retained position attribute, it is not quiet, regardless of how rarely the error path runs.

### 1.9 Q1: Alias propagation must work on expressions, not just names

The existing `numeric_aliases` is not sufficient as the implementation of the new proof.

For example:

```python
class C:
    def __init__(self, x: int):
        self.f = x

    def observe(self) -> bool:
        a = +self.f
        b = int(self.f)
        return a is b
```

The supplied `numeric_aliases` has no `attr` case.

Other important patterns:

```python
a = x or 0
b = x and x
c = x if condition else y
d = (e := x)
```

All can preserve an object.

There is also a distinction between an expression's **truth-testing use** and **value-producing use**:

```python
if x and condition:
    ...
```

versus:

```python
a = x and other
```

In the second case, `x` can be the expression's result.

The implementation must also handle chained assignments, destructuring, augmented assignments, chained comparisons, comprehension scopes, and implicit stores. A scanner that encounters something it cannot classify must invalidate affected candidates rather than simply omit edges.

**Minimal rule change:** model provenance over expression results and resolved storage locations, including fields. Use the old name-based helper as inspiration, not as the completeness argument.

### 1.10 Q1/Q2: Implicit access through locals, frames and closures

Consider:

```python
def expose(x: int):
    return locals()["x"]

x = int("1000000")
print(expose(x) is x)  # True
```

There is no syntactic read of `x` inside `expose`.

Similarly:

```python
def expose(x: int):
    return vars()["x"]
```

Other implicit readers include:

- Frame-local inspection.
- Exception tracebacks containing accessible frames.
- Tracing and profiling facilities.
- Closures and captured cells.
- Generator and coroutine frame inspection.
- Dynamic evaluation in the current scope.
- Reflection performed by code called from the function.

Python 3.13's locals semantics make this particularly worth testing.

For generators, simply rejecting `yield x` is not a complete solution. A candidate may live across suspension in an inspectable frame even if a different value is yielded.

**Minimal rule change:** explicitly establish a language-level premise that frames and implicit local inspection are unavailable, or invalidate quiet candidates where these facilities can observe them. Closures must be tracked through lexical binding resolution, not just matching name strings.

If Pystachy already excludes all these features, that is useful and should be recorded in the optimization's correctness contract.

### 1.11 Q2: An attribute receiver is not necessarily a visible field read

**Blocking issue in Q2 as written.**

```python
class C:
    def __init__(self):
        self.f = int("1000000")

def observe() -> bool:
    c = C()
    a = c.__getattribute__("f")
    b = c.__getattribute__("f")
    return a is b

print(observe())  # True
```

`C` defines no attribute hooks. It inherits `object.__getattribute__`.

The `C` instance is used only as a method receiver, exactly as Q2 permits. No syntactic `c.f` read occurs.

Likewise, for a class with a dictionary:

```python
def observe() -> bool:
    c = C()
    a = c.__dict__["f"]
    b = c.__dict__["f"]
    return a is b
```

Depending on the supported feature set, additional indirect readers include:

```python
c.__getstate__()
c.__reduce__()
c.__reduce_ex__(4)
```

A bound method can also carry a hidden reference to its receiver:

```python
m = c.method
other = m.__self__
```

The receiver restriction must not casually permit method extraction and arbitrary subsequent use of the bound method.

**Minimal rule change:** replace “used only as an attribute or method receiver” with a positive whitelist:

- A resolved direct access to an audited field.
- A resolved direct invocation of an audited method.
- Explicitly modeled identity-preserving receiver aliases.

Everything else, including reflective dunder methods, receiver dictionaries, and escaping bound methods, invalidates the field proof.

Q2 should establish that **all possible reads and writes of the slot are enumerated**, not merely that all syntactic uses of the receiver look attribute-related.

### 1.12 Q2: Attribute hooks, descriptors, slots and class mutation

Q2's exclusions are necessary but not sufficient.

Consider these distinct cases:

| Feature | Risk |
|---|---|
| Custom data descriptor | A store can invoke `__set__` and expose its RHS. A read can execute arbitrary code. |
| `__slots__` | A slot descriptor is itself an alternative access mechanism. |
| Class default | An uninitialized or deleted instance field can resolve to a class object instead. |
| Class attribute mutation | A normal field can become a descriptor after analysis of the original class definition. |
| `__class__` reassignment | An instance can acquire methods and lookup semantics excluded from the original hierarchy proof. |
| `super()` | Access and dispatch may bypass a naive receiver/class-name analysis. |
| Metaclass or class decorator | The apparent class definition may not describe its actual instances. |
| Generated methods | They can read fields with no corresponding explicit source AST. |

For example, a class change can bring an otherwise unrelated observer into play:

```python
class C:
    def __init__(self):
        self.f = int("1000000")

    def observe(self):
        return False

class D:
    def observe(self):
        return self.f is self.f

def run():
    c = C()
    c.__class__ = D
    return c.observe()

print(run())  # True for compatible ordinary Python classes
```

In an AOT compiler, this can be a layout problem as well as an identity problem.

A custom descriptor is especially important for Q3. A syntactic store into a purportedly quiet field is not a non-observing store if that assignment invokes a descriptor setter.

**Minimal rule change:** require a sealed field representation with ordinary compiler-controlled storage and lookup. In v1 exclude custom descriptors, class mutation, class reassignment, dynamic metaclasses, generated layouts, and unmodeled `super()` accesses.

`__slots__` need not be permanently forbidden, but should have an explicit proof rather than being accepted because they happen not to be properties.

### 1.13 Q2: The receiver's origin and escape proof must be closed-world

The following inference is not generally valid:

> A variable annotated `C` denotes only values whose behavior is known from class `C`.

You need to establish the exact set of possible runtime classes, including subclasses constructed in other modules, inferred returns, aliases, callbacks, and values originating at dynamic boundaries.

The restrictions on passing a receiver to a parameter annotated `C` are safe only if that parameter's own uses are included in the receiver escape analysis.

For example:

```python
def forward(c: C):
    inspect(c)
```

The annotation on `forward` cannot by itself make this safe. The proof must propagate through the body of `forward` and eventually into `inspect`, rejecting the receiver if resolution becomes incomplete.

The same applies to copying, pickling, serialization, generic object helpers, callbacks, implicit protocol methods, and extension functions.

**Minimal rule change:** use a receiver escape graph with the same transitive, fail-closed treatment as numeric identity flow. An annotation can help determine the graph; it cannot replace it.

### 1.14 What is already correctly excluded

Several provisions in the proposal are exactly right:

- `is`, `is not`, and `id()` are observers.
- Membership is an observer, including ordinary lists.
- Escapes into containers are observers unless the entire container is separately proven closed.
- A returned or yielded number is not quiet merely because its static type is numeric.
- Copying into a tracked binding is an escape.
- Conversion to `Any` is an escape.

Keep these restrictions.

For NaN in particular, test all the identity shortcuts separately:

```python
x = float("nan")

print(x == x)            # False
print(x in [x])          # True
print([x].index(x))      # 0
print({x: 1}[x])         # 1
print(x in {x})          # True
print([x] == [x])        # True
```

Ordinary exact-float scalar equality is not the same as a container's rich-comparison-with-identity-shortcut behavior.

Small-integer caching is not a soundness argument. It can merely conceal a missing companion in tests.

---

## 2. Q3 and back-out correctness

### 2.1 A greatest fixpoint is appropriate

The underlying idea is good. I would specify it as a backwards propagation of *observability*.

Let the graph contain resolved bindings and relevant expression results. An edge:

```text
A → B
```

means that the object stored in or produced by `A` may survive as the object stored in or produced by `B`.

Examples:

```text
field self.pos → local i
local i        → field self.pos
formal x       → unary-plus result
actual arg     → callee formal
integer x      → integer remainder result
```

Mark observers and unsupported cases as initially bad. Then propagate backwards:

```text
bad(A) if A has an observer
bad(A) if A has an unknown use
bad(A) if A → B and bad(B)
```

Everything remaining, subject to representation and receiver safety, is potentially quiet.

This computes the desired greatest safe subset and handles mutually recursive quiet methods naturally.

Cycles are not intrinsically dangerous. **A missing edge out of a cycle is dangerous.**

### 2.2 “Stores into quiet bindings need no condition” needs qualification

The intended statement is valid in a narrower form:

> The source of a store need not itself be quiet if the destination is proven quiet and lowering the store neither exposes the source object nor destroys identity information still needed elsewhere.

For example:

```python
tracked = obtain_number()
quiet = tracked
print(tracked is original)
```

The quiet destination need not receive a companion. But the tracked source must not lose its own companion or be treated as freshly produced.

Watch out for:

```python
a = b = x
```

and:

```python
consume((q := x), x)
```

The quiet destination must not alter the identity provenance of other results of the same expression.

The lazy field-local machinery is particularly sensitive here. A quiet read must not accidentally suppress an identity snapshot that is still required by some *other* tracked alias.

Q3 is an identity-flow rule, not permission to discard arbitrary store-side bookkeeping.

### 2.3 Quiet parameters require call-site proof

This is a separate hazard from the quiet-binding fixpoint.

```python
class Base:
    def check(self, x: int, y: int) -> bool:
        return x > 0

class Derived(Base):
    def check(self, x: int, y: int) -> bool:
        return x is y

def caller(b: Base, n: int) -> bool:
    return b.check(n, n)

print(caller(Derived(), int("1000000")))  # True
```

`Base.check` can have quiet formals. `Derived.check` cannot.

If `dyn_id_arg` decides to pass null based on the statically selected declaration rather than the complete dispatch set, the derived implementation may receive two supposedly fresh arguments.

The proposal already mentions every override for the Q1 argument rule. **Apply that same requirement to the actual null-passing codegen decision**, even when the source argument is tracked.

Also handle:

- Bound method calls.
- Inherited implementations.
- `super()` dispatch.
- Positional versus keyword argument mapping.
- Default arguments.
- Variadic forwarding.
- Function aliases and callbacks.
- Decorated or wrapped callables.
- Compiler-generated call adapters.

For any unresolved call edge, keep today's argument behavior.

### 2.4 A frozen decision is necessary, not sufficient

Running once before codegen is the right direction. It avoids a #1942-style discovery/recompile loop.

However, “the AST does not change” does not establish that the proof remains valid under later inference. For instance:

- A provisional `NONEVAR` field acquires a numeric representation.
- A type join reveals a non-exact receiver or operand.
- A previously unresolved call acquires another possible implementation.
- A compiler-synthesized method reads a field.
- Generic specialization changes the supported dispatch set.

If any such discovery invalidates the proof, it is too late to fix a missing field slot without changing layout.

The prepass must therefore use facts that are conservative **for all later legal inference outcomes**. It must not rely on whatever tentative facts happen to be available when the prepass runs.

For initial implementation, I would require:

1. All reachable modules, class definitions, bases, imports, and relevant generated operations are known.
2. Names and scopes are resolved independently of codegen order.
3. Unknown type or dispatch information is treated as potentially observing.
4. All quiet decisions are immutable before any class layout or function ABI decision.
5. Debug assertions check that subsequent lowering respects the proof.

An assertion failure during development means the optimization needs narrowing. It must not become a new user-facing rejection of a previously valid program.

### 2.5 Layout and separate compilation

The statement “no runtime/ABI change” needs refinement.

Omitting a field companion **does change object layout**, even if the compiler's public calling convention and runtime APIs remain identical. That is safe only if every layout consumer agrees.

In particular, audit the following:

- Base and derived class prefix layouts.
- `ci.fbox` inheritance and field-slot ownership.
- `ci.nbox`, flags, and subsequent field offsets.
- Allocation size calculations.
- GC scanning and tracing metadata.
- Object initialization and destruction.
- Copying and serialization paths, where supported.
- Cached IR or object files.
- Any code generator that reconstructs field offsets independently.

Quietness must be keyed by a canonical, module-qualified **field slot identity**, not just `"Class.field"` as text. Two modules may define a `Parser`. A subclass may share an inherited slot rather than define a new one.

In particular, the existing `NONEVAR` reservation rule is there for a reason. Do not remove a provisional companion solely because its current type is not yet numeric.

For separately compiled or cached modules, either:

- Include the relevant quiet-layout decisions in dependency and cache keys, and ensure all consumers are rebuilt consistently; or
- Keep the tracked layout at any boundary where agreement cannot be guaranteed.

Q2's extension-escape restriction helps but is not sufficient by itself. An extension that can access a class's native layout, construct instances, register a subclass, or invoke callbacks may be relevant even when the immediate source has no obvious `Any` conversion.

### 2.6 Does “a failing binding keeps today's tracking” guarantee back-out?

**No, not by itself.**

It guarantees local fallback only if all the following are also true:

- The proof graph is complete.
- Failure propagates backwards to all potentially identity-preserving sources.
- Call-site behavior is safe for all possible callees.
- Tracked aliases are not damaged by quiet reads and stores.
- Field layouts are consistent across all consumers.
- The optimization does not affect type acceptance or unrelated lowering decisions.

Once these are established, a single immutable prepass is a good design.

---

## 3. Answers to the open questions

### (a) Non-object base classes

**No for v1.**

I would go further initially: require a concrete class with no subclasses and no nontrivial metaclass, unless the benchmark demonstrably requires inheritance.

Inheritance is not fundamentally incompatible with quiet fields. But it requires proving:

- All inherited methods and generated operations.
- All potential runtime receiver classes.
- All relevant overrides.
- MRO and `super()` behavior.
- Descriptor resolution.
- Shared backing-slot identity and compatible layout.
- Absence of unmodeled inherited reflection or escape paths.

A non-object base can contain a perfectly ordinary inherited method that reads the candidate field through `self`, even though the candidate class's AST contains no such read.

Once the closed-world analysis has a trustworthy hierarchy and slot model, relax the restriction incrementally.

### (b) Print and f-strings as scalar uses

**No for v1.**

They are not needed to address the reported parser hot path, and they increase the proof surface considerably.

There is a sensible future whitelist for exact builtin numeric formatting:

- Exact supported numeric representation.
- Statically resolved builtin operation.
- No user-defined conversions.
- No special argument positions that expose an object.
- No supported frame-inspection path.
- Existing type distinctions preserved.

But I would require a measured benefit before adding it.

I would also remove unrestricted `range()` from v1, for the stronger identity reason above.

---

## 4. Lower-risk alternatives

The measurements suggest three different optimization opportunities. I would not assume they all need the same solution.

The original regression is:

```text
9,154M - 8,627M = 527M instructions
```

The reported `skip()` write-back increase alone is:

```text
139M - 23M = 116M instructions
```

That is approximately **22% of the total regression**, before accounting for the lost inlining. The other large identified cost is avoidable materialization.

### Ranking

| Rank | Approach | Correctness risk | Likely benefit |
|---|---|---|---|
| 1 | Delay unnecessary materialization across proven non-observing operations | Low–medium | High for token allocations |
| 2 | Optimize the `skip()` copy/update/write-back pattern while retaining layout | Low–medium | High for bookkeeping and inlining |
| 3 | Improve inlining or simplify generated identity bookkeeping | Low | Potentially substantial; measure |
| 4 | Narrow closed-class quiet fields plus dependent locals | Medium | High; targets the complete parser pattern |
| 5 | General whole-program quiet fields, locals, and parameters | High | Broadest potential benefit |
| 6 | Change the general identity representation or ABI | Very high | Uncertain |

These are engineering estimates, not measured speedups.

### 4.1 Delay materialization across proven harmless operations

The motivating example is particularly promising:

```python
begin = self.pos
if len(self.data) > 1024:
    ...
```

Why does the `len` test force the pending sharing relationship to resolve?

If:

- `self.data` is an ordinary compiler-controlled field,
- the value is an exact builtin sequence,
- length lowering cannot call user code,
- the operation cannot mutate `self.pos`,
- and no relevant observer can run,

then the lazy relationship between `begin` and `self.pos` can potentially survive the test.

Later:

- If neither reaches an observer, materialization may be avoided altogether.
- If an observer appears, resolve the sharing relationship before that observation.
- If the field is overwritten, preserve the old identity if a surviving tracked alias requires it.

This retains #1987's identity model and object layout.

The important distinction is between **a compiler bookkeeping barrier** and **a semantic identity barrier**. The former may be unnecessarily conservative.

I would instrument every forced `pys_dyn_int_box` call with its resolution reason before designing the broader proof.

### 4.2 Optimize the `skip()` pattern directly

The pattern:

```python
i = self.pos

while ...:
    i += 1

self.pos = i
```

has useful properties when the loop is a proven scalar region with no receiver mutation or callbacks.

There are two conceptually distinct cases:

1. `i` still denotes the original field object.
2. `i` has been replaced by a newly computed numeric result.

In case 1, writing the same original object back may require no change to the field or its companion.

In case 2, the new field value may be representable using the existing fresh-result state without carrying full per-iteration alias bookkeeping, provided no intermediate result was exposed.

The compiler may be able to track that distinction with control flow or a simple changed/provenance state rather than full general-purpose companion-generation machinery.

**Do not replace this with a numeric equality check.**

```python
i = self.pos
i = i + 1
i = i - 1
self.pos = i
```

The final numeric payload can equal the old payload while the Python object differs. Any optimization must preserve provenance, not infer it from equality.

This is a narrower proof than proving a field globally unobservable. It also helps code where the field *is* observed elsewhere, which quiet fields cannot optimize.

### 4.3 Address the lost inlining separately

Inspect the before/after LLVM IR and inlining remarks for `skip()`.

Possible work includes:

- Removing redundant identity state updates before LLVM sees them.
- Hoisting loop-invariant identity decisions.
- Isolating genuinely cold materialization paths.
- Adjusting the inlining strategy for small, hot generated methods.
- Ensuring unnecessary companion loads and stores do not defeat simplification.

Inlining by itself will not recover allocations that remain semantically present, but the lost downstream optimization may be significant.

This is worth measuring independently because it can improve other tracked functions without changing identity semantics.

### 4.4 If quiet bindings are needed, implement a narrower v1

I would target:

- Closed, ordinary, non-inherited classes.
- Private compiler-controlled field storage.
- Exact builtin numeric representations.
- Resolved direct field accesses.
- Straightforward local aliases.
- Exact scalar comparisons, truth tests, supported indexing, and audited arithmetic.
- No parameter optimization initially unless measurements show it is necessary.
- No changes to public call behavior.
- No reflective, dynamic, or unresolved receiver operations.

Retain companions in the layout in the first experimental version if practical, and optimize away their use for the proven quiet paths. This separates two questions:

1. Can we eliminate the hot bookkeeping and allocation?
2. Is removing the physical slots additionally worthwhile?

Four slots per parser instance sound less important than a box allocation per token. Measure the difference rather than coupling the layout change to the hot-path optimization from the start.

“Only fields” in isolation is unlikely to be sufficient: the hot aliases need to be able to participate in the proof. But fields plus their narrowly defined local provenance closure may recover most of the benefit without general interprocedural parameter analysis.

---

## 5. Validation

I would add the following beyond the planned tests.

### 5.1 Exact builtin identity traps

These should be the first new correctness tests.

```python
def remainder(x: int) -> bool:
    a = x % (1 << 50)
    b = x % (1 << 50)
    return a is b

def range_stop(x: int) -> bool:
    return range(x).stop is range(x).stop

def range_start(x: int) -> bool:
    return range(x, x + 10).start is range(x, x + 20).start

def range_step(x: int) -> bool:
    return range(0, x, x).step is range(0, x, x).step
```

Run each with runtime-created integers outside the small-integer cache.

Test the same flows from a field, local, and parameter, including a version comparing the result to an independently tracked original.

Add remainder sign and magnitude variants and exercise both small and multi-digit CPython integer paths.

### 5.2 Alias propagation

Test each independently:

```python
a = +x
a = int(x)
a = float(x)
a = x or other
a = x and other
a = x if cond else other
a = (b := x)
a = b = x
```

For fields, substitute `self.f` for `x`.

Also test:

- One quiet and one tracked target of the same assignment.
- A walrus result passed directly to an observer.
- A chained comparison where one operation is scalar and the next is not.
- Augmented assignment.
- Tuple unpacking and reassignment.
- A loop-carried alias surviving several field overwrites.
- An alias that becomes observable only on an exception path.

### 5.3 Dispatch and conversion

Where supported:

- `int` and `float` subclasses implementing reflected arithmetic.
- A reflected comparison that observes the operand and returns `NotImplemented`.
- A comparison returning a non-boolean object.
- User-defined numeric conversion.
- User-defined truth testing.
- Sequence subclasses overriding `__getitem__`.
- Slice objects whose bounds are inspected.
- Shadowed builtins at local, module, and imported-name scope.
- `True` and `False` crossing parameters annotated `int`.
- A tracked caller invoking a quiet base implementation versus a tracked override.

### 5.4 Receiver escape and hidden field access

Add cases for:

```python
c.__dict__["f"]
c.__getattribute__("f")
c.__getstate__()
c.method.__self__
```

And, where supported:

- `super()` accessing inherited storage.
- Inherited methods reading a derived class's candidate field.
- A subclass in another module.
- A subclass adding an observer after a base class's definition.
- Ordinary slot descriptors.
- Custom descriptor reads and writes.
- Deleting an instance attribute to expose a class default.
- Class attribute replacement after instance construction.
- `__class__` reassignment.
- Copying and pickling.
- Escaping bound methods.
- An exception exposing a receiver through `AttributeError.obj`.

Some of these should be proof-level tests rather than executable programs if Pystachy deliberately does not support the feature.

### 5.5 Frame and lifetime tests

Where the language supports them:

- `locals()` and no-argument `vars()`.
- Nested functions capturing a numeric binding.
- Capture through a default argument.
- A generator suspended while holding an otherwise quiet candidate.
- A traceback exposing frame locals.
- A callback inspecting its caller.
- A replacement `sys.stdout` performing caller-frame inspection.

For unsupported features, document the exclusion and ensure future frontend support cannot silently bypass quietness analysis.

### 5.6 NaN and container shortcuts

Beyond list membership:

- `list.index`.
- `list.count`.
- Dict insertion and lookup.
- Set insertion and membership.
- List and tuple equality.
- Removal by value.
- Multiple distinct NaNs with identical payloads.
- One NaN copied through several fields and aliases.

Test both same-object and different-object cases. An optimization can be wrong by merging identities as well as by splitting them.

### 5.7 Fixpoint and ordering tests

Construct a quiet recursive SCC with an observer at varying distances:

```text
field → local → parameter → parameter → field
                            |
                            └── observer
```

Every predecessor capable of preserving the observed object must become tracked.

Then test:

- The observer appearing in a later-loaded module.
- Reversing module traversal order.
- Reversing class and function definition order where semantically permissible.
- Duplicate class names in different modules.
- An imported alias of a class or function.
- A provisional `None` field later inferred numeric.
- A field that becomes a union after a type join.
- A quiet caller/parameter cycle with one unresolved indirect call.
- A non-dynamic entry module importing a dynamic module transitively.

The final quiet classification and layouts should be independent of traversal order.

### 5.8 Layout, GC, and existing behavior

Extend `tools/test_identity_scope.py` with at least:

1. A fully tracked program.
2. A mixed class containing quiet and tracked numeric fields.
3. A mixed class containing provisional and initialized fields.
4. An inherited layout, even if inheritance makes all candidate fields nonquiet.
5. Two modules defining classes with identical names.
6. A program with no dynamic `Any`, whose layout and behavior must remain unchanged.

Exercise GC while tracked companions coexist with quiet fields. Include updates on either side of an omitted companion slot so that offset errors are detectable.

Verify that existing accepted programs still compile with the optimization enabled. A proof failure must produce a tracked binding, never a frontend or lowering error.

### 5.9 Differential and performance validation

I would add an internal switch that disables the new optimization without otherwise changing the compiler.

For every relevant test compare:

```text
CPython 3.13
Pystachy with #1987 tracking
Pystachy with quiet optimization
```

Compare observable values, identity relationships, exceptions, and output. Do not compare the literal numeric values returned by `id()` across processes.

For the benchmark, measure separately:

- Calls to `pys_dyn_int_box` and related boxing helpers.
- Actual allocations, not just helper calls.
- Forced lazy-sharing resolutions by reason.
- Companion loads and stores.
- `skip()` inlining status.
- Instruction counts in `skip()`, `string()`, and `number()`.
- Parser object size and initialization cost.
- Total instructions on both successful and malformed JSON inputs.

I would also run ablations:

| Build | Purpose |
|---|---|
| Baseline #1987 | Establish current cost |
| Materialization improvements only | Isolate token allocation savings |
| `skip()` improvements only | Isolate bookkeeping and inlining |
| Quiet analysis with retained field layout | Measure hot-path benefit |
| Quiet analysis with omitted slots | Measure incremental layout benefit |

This tells you whether the most invasive part of the proposal is actually paying for itself.

---

## Proposed revised rules for v1

I would put something like the following in the design document.

**Q1 — Proven non-observing uses.** Every possible use of a candidate object is either:

- An audited operation on exact supported builtin representations that neither exposes nor preserves the object's identity, including on exceptional paths; or
- An explicitly modeled identity-flow edge to another quiet binding or expression result.

Potentially identity-preserving operations propagate provenance. Unknown uses, unresolved calls, user dispatch, and reflective access fail the proof. `range`, printing, and formatting are not general scalar sinks.

**Q2 — Closed field storage.** A quiet field belongs to a closed, compiler-controlled class layout. Every possible read, write, and receiver escape is enumerated, including implicit and generated operations. Only proven ordinary field accesses and resolved audited methods are admitted. Any unmodeled receiver use invalidates the field proof.

**Q3 — Backward observability closure.** Compute the greatest subset satisfying Q1 and Q2 over canonical binding identities and expression provenance. An observer, unsupported use, or unknown edge invalidates all identity-preserving predecessors. Quiet codegen must preserve the identity behavior of every tracked source and alias. A quiet call argument may omit its companion only when all possible callees permit it.

**Q4 — Frozen compilation contract.** The proof must be valid for all subsequent legal inference and lowering outcomes, be finalized before layout, and be shared consistently by every code generator and layout consumer. Where this cannot be established, retain the existing tracked representation.

---

## Bottom line

The central insight is correct: **identity is a property of an object's possible future observations, not an inherent requirement of every numeric binding.** A whole-program backwards observability proof can exploit that.

But the current proposal conflates several distinct properties:

- Numeric operation versus identity-destroying operation.
- Annotated builtin versus exact builtin.
- Attribute receiver versus fully enumerated field access.
- Immutable analysis inputs versus a proof valid under every later lowering decision.

The `range()` and integer `%` examples alone are sufficient to block the current Q1 whitelist.

For #2115, I would first attack unnecessary materialization and the `skip()` write-back path while retaining #1987's representation. If that does not recover enough of the 527M instructions, proceed with closed-class quiet fields and their dependent local aliases, under the revised rules. Add parameter elimination, inheritance, formatting, and physical slot removal only as separately measured extensions.