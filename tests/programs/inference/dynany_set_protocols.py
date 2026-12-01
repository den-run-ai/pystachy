# pystachy: dynamic-any
# What builtins and protocols give for sets and frozensets held in Any values (#775): str() and
# repr() as CPython prints them (set() and frozenset() when empty), format() with an empty spec
# only, hash() of a frozenset and TypeError for a set, isinstance(), type() and its name, the
# set_iterator, and CPython's TypeError for indexing, reversal, arithmetic and conversions.
from typing import Any

s: Any = {1, 2, 3}
f: Any = frozenset({2, 3, 4})
e: Any = set()
z: Any = frozenset()
n: Any = {(1, 2), frozenset({5}), None, 2.5}
print(str(s), repr(f), str(e), repr(z), f"{s}|{f}", format(s, ""), len(str(n)))
same: Any = frozenset({4, 3, 2})
ones: Any = [frozenset({1}), frozenset([1.0]), frozenset([True])]
print(hash(f) == hash(same), hash(z) == hash(frozenset(e)), hash(ones[0]) == hash(ones[1]) == hash(ones[2]), hash(f) == hash(z))
print(isinstance(s, set), isinstance(f, frozenset), isinstance(s, frozenset), isinstance(f, set))
print(isinstance(s, (frozenset, set)), isinstance(f, (list, tuple)), isinstance(s, object), isinstance(e, set))
print(type(s).__name__, type(f).__name__, type(z).__name__, type(s) is set, type(f) is frozenset, type(s) is frozenset)
print(type(s) == type(e), type(s) != type(f), type(f) == type(z), type(s) is list, type(s).__qualname__, type(f).__module__)
it: Any = iter(s)
print(type(it).__name__, next(it), next(it), next(it), next(it, "done"), type(iter(f)).__name__)
for k in range(12):
    try:
        if k == 0:
            print(hash(s))
        elif k == 1:
            print(format(s, "x"))
        elif k == 2:
            print(s[0])
        elif k == 3:
            s[0] = 1
        elif k == 4:
            del s[0]
        elif k == 5:
            print(reversed(s))
        elif k == 6:
            print(-s)
        elif k == 7:
            print(abs(f))
        elif k == 8:
            print(int(s))
        elif k == 9:
            print(float(f))
        elif k == 10:
            print(s[1:2])
        else:
            print(f"{f:>9}")
    except TypeError as err:
        print("TypeError:", err)
print(bool(s), bool(e), not z, "yes" if f else "no", len(s), len(z), id(s) == id(s))
