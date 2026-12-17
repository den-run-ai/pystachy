# Pystachy v0.12.0-rc.2 pre-stable review: findings (Fable)

Runtimes: CPython 3.13.18 (`python3.13 -I`), Pystachy v0.12.0-rc.2 and v0.11.0 published archives
(`run`, plus `build` for AOT and `PYSTACHY_GC_STRESS_PROGRAM=1` for GC stress). All probes are under
`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/` (`A/`, `B/`, `C/`, `D/`, final reproducers in `findings/`). Each `NAME.py` there has
`NAME.cpy.out`, `NAME.rc.out`, `NAME.old.out` (and `.gc.out`, `.aot.out`) beside it; the last line of each is the exit status.

Verdict: **three major alpha-introduced regressions** (programs v0.11.0 compiles and runs correctly, which rc.2
runs wrongly or rejects). F2 and F3 are silent wrong results. No crash, LLVM error or GC failure was found.

## F1. major, alpha-introduced: stdlib functions that are C builtins in CPython are bound as methods

A class attribute `Callable` holding `operator.add`, `bisect.bisect_left`, `heapq.heappush`, `functools.reduce`,
`keyword.iskeyword`, `stat.S_ISDIR`, `decimal.getcontext`, ... is read through an object. In CPython these are
`builtin_function_or_method` objects, which have no `__get__` and are never bound, so the call runs with the given
arguments. v0.11.0 ran them unbound (correct). rc.2 treats lib/'s Python reimplementation as a Python function and
binds the object: the call raises `TypeError` (arity), or the new `NotImplementedError` of #2105, or the read is
rejected at compile time with a message that says "CPython binds the object", which is false for these.
Five shapes, all v0.11.0-correct:

### F1a: default beside another object's own assignment -> TypeError at run time

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F1a_accelerated_default.py`

```python
import operator
from typing import Callable


class Op:
    apply: Callable[[int, int], int] = operator.add

    def __init__(self, name: str) -> None:
        self.name = name


plus = Op("+")
times = Op("*")
times.apply = operator.mul
for op in [plus, times]:
    print(op.name, op.apply(6, 7))
```

- CPython 3.13.18:

```
+ 13
* 42
exit 0
```
- rc.2 (JIT run):

```
exit 1
stderr: TypeError: add() takes 2 positional arguments but 3 were given
```
- v0.11.0:

```
+ 13
* 42
exit 0
```
- rc.2 GC stress:

```
exit 1
stderr: TypeError: add() takes 2 positional arguments but 3 were given
```
- rc.2 AOT:

```
exit 1
stderr: TypeError: add() takes 2 positional arguments but 3 were given
```

### F1b: a subclass's replacement read through the base (#2087 shape) -> TypeError

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F1b_accelerated_override.py`

```python
import operator
from typing import Callable, ClassVar


class Fold:
    step: ClassVar[Callable[[int, int], int]] = max

    def run(self, xs: list[int]) -> int:
        acc = xs[0]
        for x in xs[1:]:
            acc = self.step(acc, x)
        return acc


class Sum(Fold):
    step: ClassVar[Callable[[int, int], int]] = operator.add


for f in [Fold(), Sum()]:
    print(type(f).__name__, f.run([3, 9, 4]))
```

- CPython 3.13.18:

```
Fold 9
Sum 16
exit 0
```
- rc.2 (JIT run):

```
Fold 9
exit 1
stderr: TypeError: add() takes 2 positional arguments but 3 were given
```
- v0.11.0:

```
Fold 9
Sum 16
exit 0
```
- rc.2 GC stress:

```
Fold 9
exit 1
stderr: TypeError: add() takes 2 positional arguments but 3 were given
```
- rc.2 AOT:

```
Fold 9
exit 1
stderr: TypeError: add() takes 2 positional arguments but 3 were given
```

### F1c: plain `ClassVar[Callable]` read through `self` -> now a compile-time rejection

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F1c_accelerated_rejected.py`

```python
import bisect
from typing import Callable, ClassVar


class Index:
    locate: ClassVar[Callable[[list[int], int], int]] = bisect.bisect_left

    def __init__(self, keys: list[int]) -> None:
        self.keys = sorted(keys)

    def find(self, k: int) -> int:
        return self.locate(self.keys, k)


print(Index([5, 1, 3]).find(3), Index([5, 1, 3]).find(4))
```

- CPython 3.13.18:

```
1 2
exit 0
```
- rc.2 (JIT run):

```
exit 1
stderr: F1c_accelerated_rejected.py:12: error: class attribute 'locate' of 'Index' holds a function (locate = ...): reading it through an object is not supported (CPython binds the object to the function's first parameter, as for a method); read it through the class (Index.locate), or define locate with def
```
- v0.11.0:

```
1 2
exit 0
```

### F1d: the new NotImplementedError of #2105 fires for a program CPython runs

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F1d_accelerated_notimplemented.py`

```python
import bisect
import functools
from typing import Callable


class H:
    find: Callable[[list[int], int], int] = bisect.bisect_left
    fold: Callable[[Callable[[int, int], int], list[int]], int] = functools.reduce


a = H()
b = H()
b.find = bisect.bisect_right
b.fold = functools.reduce
xs = [1, 3, 3, 5]
try:
    print(a.find(xs, 3), b.find(xs, 3))
except NotImplementedError as e:
    print("NotImplementedError", e)
print(a.fold(max, xs), b.fold(min, xs))
```

- CPython 3.13.18:

```
1 3
5 1
exit 0
```
- rc.2 (JIT run):

```
NotImplementedError calling <function bisect_left> bound to a 'H' object (a function that a class attribute holds, which CPython binds) is not supported here
exit 1
stderr: NotImplementedError: calling <function reduce> bound to a 'H' object (a function that a class attribute holds, which CPython binds) is not supported here
```
- v0.11.0:

```
1 3
5 1
exit 0
```
- rc.2 GC stress:

```
NotImplementedError calling <function bisect_left> bound to a 'H' object (a function that a class attribute holds, which CPython binds) is not supported here
exit 1
stderr: NotImplementedError: calling <function reduce> bound to a 'H' object (a function that a class attribute holds, which CPython binds) is not supported here
```
- rc.2 AOT:

```
NotImplementedError calling <function bisect_left> bound to a 'H' object (a function that a class attribute holds, which CPython binds) is not supported here
exit 1
stderr: NotImplementedError: calling <function reduce> bound to a 'H' object (a function that a class attribute holds, which CPython binds) is not supported here
```

### F1e: factory-chosen callback (#2082 shape) -> TypeError

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F1e_accelerated_factory.py`

```python
import operator
from typing import Callable, ClassVar


def pick(name: str) -> Callable[[int, int], int]:
    if name == "+":
        return operator.add
    if name == "max":
        return max
    return operator.mul


class Plus:
    apply: ClassVar[Callable[[int, int], int]] = pick("+")


class Times:
    apply: ClassVar[Callable[[int, int], int]] = pick("*")


class Max:
    apply: ClassVar[Callable[[int, int], int]] = pick("max")


print(Plus.apply(6, 7), Times.apply(6, 7), Max.apply(6, 7))
print(Max().apply(6, 7))
print(Plus().apply(6, 7), Times().apply(6, 7))
```

- CPython 3.13.18:

```
13 42 7
7
13 42
exit 0
```
- rc.2 (JIT run):

```
13 42 7
7
exit 1
stderr: TypeError: add() takes 2 positional arguments but 3 were given
```
- v0.11.0:

```
13 42 7
7
13 42
exit 0
```
- rc.2 AOT:

```
13 42 7
7
exit 1
stderr: TypeError: add() takes 2 positional arguments but 3 were given
```

Affected functions (lib/ defines them with `def`, CPython's are builtins; found by `/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/A/libscan.py`):
`operator.*`, `bisect.bisect*/insort*`, `heapq.heappush/heappop/heapify/heapreplace/heappushpop`,
`functools.reduce/cmp_to_key`, `hashlib.md5/sha1/sha224/sha256`, `hmac.compare_digest`,
`keyword.iskeyword/issoftkeyword`, `stat.S_IS*/S_IMODE/S_IFMT/filemode`, `csv.reader/writer/...`,
`decimal.getcontext/setcontext/localcontext`, `warnings.warn`, `io.text_encoding`.
Verified by running: `operator.sub/lt/getitem/concat/add/mul`, `bisect.bisect/bisect_left/bisect_right`, `heapq.heapify`,
`functools.reduce`, `keyword.iskeyword`, `stat.S_ISDIR`, `decimal.getcontext`; the rest of the list comes from the scan only.
Sweep: `/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/A/lib/l01..l30.py`; l01-l06, l15, l16, l27, l29 are v0.11.0-correct and rc.2-wrong.

Responsible code: the "does CPython bind this" test only exempts the STANDINS modules
(`src/pystachy_compiler/specs.py:48`: zlib, binascii, _codecs, atexit, abc, _struct, _thread, _io, unicodedata,
itertools, _weakref, gc): `binds_receiver` in `src/pystachy_compiler/declarations.py:3851`,
`gen_bound_callback_code` (`calls.py:856`) and `gen_unbound_callback_code` (`calls.py:713`). lib/operator.py,
bisect.py, heapq.py, functools.py, keyword.py, stat.py, decimal.py, hashlib.py, csv.py are not in that table.
Binding through objects first appears in v0.12.0-alpha.1 (`gen_instance_callback`/`gen_bound_callback_code` are
absent from v0.11.0's calls.py); #2087 and #2105 widened it. lib/compatibility.md ("Pure-Python accelerators")
does not document this. No existing test covers it.

## F2. major, alpha-introduced, silent wrong result: `f"{x}"`, `"{}".format(x)`, `format(x)` print `None` for every list/dict item once one subclass object is stored among such items

Once a program stores one `list`/`dict` subclass object among `list[int]` (or `dict[str, int]`) items, #2057 makes
every container with such items hold the family union. Formatting a plain `list[int]`/`dict` item of any of those
containers with an f-string field without conversion, `str.format` or `format()` yields the text `None`.
`str(x)`, `repr(x)`, `f"{x!r}"`, `f"{x!s}"`, `"%s" % x` and `print(x)` are correct. Same under GC stress and AOT.

### F2a: unrelated list (v0.11.0 correct)

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F2a_format_unrelated_list.py`

```python
class Stack(list[int]):
    pass


stacks: list[list[int]] = [[0]]
stacks.append(Stack([1]))

table = [[1, 2], [3]]
for row in table:
    print(f"row {row}")
print("first: {}".format(table[0]), format(table[1]), f"{len(stacks)}")
```

- CPython 3.13.18:

```
row [1, 2]
row [3]
first: [1, 2] [3] 2
exit 0
```
- rc.2 (JIT run):

```
row None
row None
first: None None 2
exit 0
```
- v0.11.0:

```
row [1, 2]
row [3]
first: [1, 2] [3] 2
exit 0
```
- rc.2 GC stress:

```
row None
row None
first: None None 2
exit 0
```
- rc.2 AOT:

```
row None
row None
first: None None 2
exit 0
```

### F2b: unrelated dict of dicts (v0.11.0 correct)

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F2b_format_unrelated_dict.py`

```python
class Counts(dict[str, int]):
    pass


def report(groups: dict[str, dict[str, int]]) -> None:
    for name, g in groups.items():
        print(f"{name}: {g}")


seen: dict[str, dict[str, int]] = {"plain": {"y": 2}}
seen["all"] = Counts()
seen["all"]["x"] = 1
report({"a": {"k": 1}, "b": {}})
print(len(seen))
```

- CPython 3.13.18:

```
a: {'k': 1}
b: {}
2
exit 0
```
- rc.2 (JIT run):

```
a: None
b: None
2
exit 0
```
- v0.11.0:

```
a: {'k': 1}
b: {}
2
exit 0
```
- rc.2 GC stress:

```
a: None
b: None
2
exit 0
```

### F2c: through a `list[int]` parameter and a dict value (v0.11.0 correct)

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F2c_format_param.py`

```python
class Stack(list[int]):
    pass


def show(label: str, row: list[int]) -> str:
    return f"{label}={row}"


def lines(rows: list[list[int]]) -> list[str]:
    return [show("r", r) for r in rows] + [f"{r!s}/{r!r}/{r}" for r in rows]


stacks: list[list[int]] = [[0]]
stacks.append(Stack([1]))
print(lines([[1, 2], [3]]), show("v", [4]))
by = {"k": [5, 6]}
print(f"{by['k']}", "{0}".format(by["k"]), "%s" % by["k"], str(by["k"]), f"{by}")
```

- CPython 3.13.18:

```
['r=[1, 2]', 'r=[3]', '[1, 2]/[1, 2]/[1, 2]', '[3]/[3]/[3]'] v=[4]
[5, 6] [5, 6] [5, 6] [5, 6] {'k': [5, 6]}
exit 0
```
- rc.2 (JIT run):

```
['r=None', 'r=None', '[1, 2]/[1, 2]/None', '[3]/[3]/None'] v=[4]
None None [5, 6] [5, 6] {'k': [5, 6]}
exit 0
```
- v0.11.0:

```
['r=[1, 2]', 'r=[3]', '[1, 2]/[1, 2]/[1, 2]', '[3]/[3]/[3]'] v=[4]
[5, 6] [5, 6] [5, 6] [5, 6] {'k': [5, 6]}
exit 0
```

### F2d: the shape #2057 newly accepts (v0.11.0 rejected it; rc.2 compiles it to wrong output)

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F2d_format_new_shape.py`

```python
class Stack(list[int]):
    pass


made = [[i] for i in range(2)]
made.append(Stack([1, 2]))
print([f"{x}" for x in made], [f"{x!r}" for x in made], ["{}".format(x) for x in made], [format(x) for x in made])
x = made[0]
y = made[2]
print(f"{x} {y} {made[1]} {made}")
```

- CPython 3.13.18:

```
['[0]', '[1]', '[1, 2]'] ['[0]', '[1]', '[1, 2]'] ['[0]', '[1]', '[1, 2]'] ['[0]', '[1]', '[1, 2]']
[0] [1, 2] [1] [[0], [1], [1, 2]]
exit 0
```
- rc.2 (JIT run):

```
['None', 'None', '[1, 2]'] ['[0]', '[1]', '[1, 2]'] ['None', 'None', '[1, 2]'] ['None', 'None', '[1, 2]']
None [1, 2] None [[0], [1], [1, 2]]
exit 0
```
- v0.11.0:

```
exit 1
stderr: F2d_format_new_shape.py:6: error: expected list[int], got Stack: an object of a class that derives from list is not stored or passed as a list yet, where it would lose its class (declare Stack there, leave a parameter unannotated, or copy the items with list(...))
```

Responsible code: `gen_format_` in `src/pystachy_compiler/expressions.py`, the `self.object_union(v.t)` branch,
line 2934: `member = self.uget(...) if members[i] in self.classes else self.scalar_view(v)`. `gen_object_union`
(`unions.py:34`) returns True for a builtin family (`bfamily(self, t) != ""`), whose `list[int]`/`dict[...]`
member is no class and no scalar; `gen_scalar_view` (`unions.py:375`) then hands the box to the runtime as a
scalar union and it prints `None`. The root is older: with the list that holds the subclass object itself,
v0.11.0 prints `None` too (`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/B/F2c.py`: `rows: list[list[int]] = [[0], [1]]; rows.append(Loud([1, 2])); f"{rows[0]}"`).
What the alphas changed is the reach: #2057 (alpha.2) gives the union layout to every such container of the
program, so unrelated containers that v0.11.0 formatted correctly now print `None`.

## F3. major, alpha-introduced, silent wrong result: `d |= other` on a plain dict from an unrelated container copies instead of mutating

Same trigger as F2 for dicts: one `dict` subclass object stored among `dict[str, int]` items. Then `|=` on a plain
dict read from any other container of dicts (a loop variable, a local, a `dict[str, int]` parameter) rebinds a copy;
the container's dict is unchanged. v0.11.0 is correct. This looks like the mechanism of the filed #2110, but #2110
is described as pre-existing and about subclass objects; here the objects are plain dicts in containers that never
hold a subclass object, and v0.11.0 ran them correctly, so it is a regression. Plain lists are fine
(`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/B/F3b_iadd_plain_list.py`: `+=`/`*=` mutate in place on all three).

### F3a

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F3a_ior_plain_dict.py`

```python
class Bag(dict[str, int]):
    pass


bags: list[dict[str, int]] = [{"a": 1}]
bags.append(Bag())

configs = [{"k": 1}, {}]
for c in configs:
    c |= {"debug": 0}
first = configs[0]
first |= {"x": 9}
print(configs, first is configs[0])
```

- CPython 3.13.18:

```
[{'k': 1, 'debug': 0, 'x': 9}, {'debug': 0}] True
exit 0
```
- rc.2 (JIT run):

```
[{'k': 1}, {}] False
exit 0
```
- v0.11.0:

```
[{'k': 1, 'debug': 0, 'x': 9}, {'debug': 0}] True
exit 0
```
- rc.2 GC stress:

```
[{'k': 1}, {}] False
exit 0
```
- rc.2 AOT:

```
[{'k': 1}, {}] False
exit 0
```

### F3b: through a helper's `dict[str, int]` parameter

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/F3b_ior_helper.py`

```python
class Bag(dict[str, int]):
    pass


def merge(target: dict[str, int], extra: dict[str, int]) -> None:
    target |= extra


bags: list[dict[str, int]] = [{"a": 1}]
bags.append(Bag())
configs = [{"k": 1}, {}]
for c in configs:
    merge(c, {"m": 2})
table = {"x": {"k": 1}}
for name in table:
    t = table[name]
    t |= {"n": 3}
print(configs, table)
```

- CPython 3.13.18:

```
[{'k': 1, 'm': 2}, {'m': 2}] {'x': {'k': 1, 'n': 3}}
exit 0
```
- rc.2 (JIT run):

```
[{'k': 1}, {}] {'x': {'k': 1}}
exit 0
```
- v0.11.0:

```
[{'k': 1, 'm': 2}, {'m': 2}] {'x': {'k': 1, 'n': 3}}
exit 0
```
- rc.2 GC stress:

```
[{'k': 1}, {}] {'x': {'k': 1}}
exit 0
```

Responsible code (probable): `gen_augassign` in `src/pystachy_compiler/statements.py` (from line 1496); the in-place
dict branch at about line 1824, `if is_dict(unopt(cur.t)) and op == "|"`, does not hold for the family union type
`Bag | dict[str,int]`, so the statement falls through to `cur = cur | rhs`. #2057's program-wide widening
(`src/pystachy_compiler/program.py`, `builtin_bases.py`) is what brings unrelated dicts into that union.

## Pre-existing (v0.11.0 behaves the same; not release blockers)

### P1. pre-existing, silent wrong result: a function stored at run time in a `ClassVar[Callable[...] | None]` is not bound

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/P1_optional_classvar_unbound.py`

```python
from typing import Callable, ClassVar


class C:
    f: ClassVar[Callable[[int], int] | None] = None

    def __init__(self) -> None:
        self.g: Callable[[int], int] | None = None


def neg(o: object, x: int = 0) -> int:
    return -x


c = C()
print(c.f is None, c.g is None)
C.f = neg
c.g = neg
f = c.f
g = c.g
if f is not None and g is not None:
    print(f(5), g(5))
C.f = abs
h = c.f
if h is not None:
    print(h(-5))
```

- CPython 3.13.18:

```
True True
-5 0
5
exit 0
```
- rc.2 (JIT run):

```
True True
0 0
5
exit 0
```
- v0.11.0:

```
True True
0 0
5
exit 0
```

### P2. pre-existing: `os.path.basename` (a Python function in CPython, which binds) runs unbound

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/P2_ospath_basename_unbound.py`

```python
import os.path
from typing import Callable


class H:
    f: Callable[[str], str] = os.path.basename


a = H()
b = H()
b.f = os.path.basename
print(a.f("a/b"), b.f("a/b"), H.f("a/b"))
```

- CPython 3.13.18:

```
exit 1
stderr: TypeError: basename() takes 1 positional argument but 2 were given
```
- rc.2 (JIT run):

```
b b b
exit 0
```
- v0.11.0:

```
b b b
exit 0
```

### P3. pre-existing, minor: a bytearray held in `Any` does not repeat by `__index__` and rejects item/slice assignment

#2097 made lists, strs and tuples in `Any` repeat by `__index__()`; a bytearray still raises TypeError, as in v0.11.0.

`/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/findings/P3_any_bytearray.py`

```python
# pystachy: dynamic-any
from typing import Any


class Idx:
    def __index__(self) -> int:
        return 3


def rep(a: Any, b: Any) -> Any:
    return a * b


try:
    print(rep(bytearray(b"z"), Idx()))
except TypeError as e:
    print("TypeError", e)
try:
    print(rep(Idx(), bytearray(b"z")))
except TypeError as e:
    print("TypeError", e)
ba: Any = bytearray(b"abcdef")
try:
    ba[1:3] = bytearray(b"XYZ")
except TypeError as e:
    print("TypeError", e)
try:
    ba[0] = 65
except TypeError as e:
    print("TypeError", e)
print(ba)
```

- CPython 3.13.18:

```
bytearray(b'zzz')
bytearray(b'zzz')
bytearray(b'AXYZdef')
exit 0
```
- rc.2 (JIT run):

```
TypeError expected int, got Idx
TypeError unsupported operand type(s) for *: 'Idx' and 'bytearray'
TypeError 'bytearray' object does not support item assignment
bytearray(b'Abcdef')
exit 0
```
- v0.11.0:

```
TypeError expected int, got Idx
TypeError unsupported operand type(s) for *: 'Idx' and 'bytearray'
TypeError 'bytearray' object does not support item assignment
bytearray(b'Abcdef')
exit 0
```

### P4. pre-existing, minor (message only)

`x in d.keys()` for an `Any` list `x` (dynamic-any) raises `TypeError: expected str, got list`; CPython's message is
`unhashable type: 'list'`. Same in v0.11.0. `/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/A/sb/s04.py`.

## Areas checked with no finding

Counts are programs run on all three runtimes; "statements" are single statements appended to a fixed prefix and run
separately on all three by `/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad/review/v012.9KmZ/fable/each.py`.

| Area | Probes | Result |
|---|---|---|
| A: binding through objects vs class, subclass overrides through base variables, multi-level hierarchies, `type(self).f`, classmethods | 12 programs (`A/a01-a07`, `b06`, `d01`, `d03`, `e01`, `e03`) | no finding beyond F1; rc.2 fixes v0.11.0 wrong results |
| A: factories, closures, cross-module late adapters, class stores | 6 (`A/d05`, `d06`, `a05`, `a06`, `mm/m01`, `c06`) | no finding beyond F1 |
| A: `==`/`is` of bound callbacks, plain Callables, bound methods, list of Callables | 4 (`A/a02`, `a03`, `d03`, `d05`) | only the documented `is` deviation |
| A: saved bound callbacks after class/instance stores, evaluation order of receiver and arguments | 4 (`A/a05`, `b04`, `d04`, `d06`) | no finding |
| A: things CPython does not bind (builtins, bound methods, builtin types, stand-in C modules) | 8 (`A/b01-b05`, `b01b`, `b01c`, `d02`, `f01-f04`) | F1 for lib/ accelerators; others correct or rejected as in v0.11.0 |
| A: stdlib function sweep | 30 (`A/lib/l01-l30`) | F1, P2 |
| A: unbindable signatures / NotImplementedError | 2 (`A/d01`, `lib/l24`) | documented deviation only, apart from F1d |
| A: dataclass, NamedTuple, exceptions, generic class, unions, optional | 5 (`A/b05`, `e01-e03`, `mm/m02`) | P1 |
| A: GC stress and AOT of bound callbacks and (receiver, closure) pairs | 4 (`A/a06`, `g01`, `g02`, `mm/m01`) | no finding |
| A: other changes in the #2082 range (shadowed builtins, `except ... as` over a module name, object `in` lists) | 4 (`A/sb/s01-s04`) | P4 only |
| B: list operations on family-tagged lists (slices, sort, copy, `+`, `*`, search, remove, unpacking) | 5 programs + 18 statements (`B/b01-b04`, `c01`, `d01`) | F2 |
| B: dict operations, views, `fromkeys`, `setdefault`, merge | 2 programs + 19 statements (`B/c02`, `d03`) | no finding |
| B: overriding subclasses, aliasing and mutation, fields, parameters, closures, generators | 3 programs + 18 statements (`B/c03-c05`, `d02`) | F2, F3 |
| B: in-place operators on plain lists | 1 (`B/F3b_iadd_plain_list`) | no finding |
| C: mapping patterns (guards, `**rest`, order, int/bool/float keys, nested, mutation) | 23 statements (`C/m01`), 2 rejected | no finding |
| C: class patterns (properties, `__match_args__`, keywords, nested, `__eq__`, failed-match bindings) | 23 statements (`C/k01`), 6 rejected | no finding |
| C: `Any` subject with class patterns | 4 statements (`C/k02`), all rejected by rc.2 and not run correctly by v0.11.0 | not exercised |
| C: protocol `object` parameters | 9 statements (`C/p01`), 1 rejected | no finding |
| D: `__index__` repetition, bytearray slices in `Any`, generator slice assignment | 21 statements + 1 program (`D/x01`, `y01`) | P3 |
| D: object searches in lists of lists | 33 statements (`D/x02`, `x03`), 20 rejected | no finding (2**70 needle without python-int: documented OverflowError) |
| D: promoting ints: bytearray slice bounds, walrus in list method arguments, big ints | 12 statements + 2 programs (`D/x04`, `F4*`) | no finding (bounds past 64 bits: documented OverflowError, semantics.md:223) |
| D: nested mixed `Any` displays (#2099) | 0 | not probed (out of time) |

Total: about 105 programs and about 200 single-statement probes.
