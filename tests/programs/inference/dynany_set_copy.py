# pystachy: dynamic-any
# copy.copy() and copy.deepcopy() of sets and frozensets held in Any values (#775), as CPython's
# copy gives them: a shallow copy of a set is a new set and of a frozenset the frozenset itself;
# a deep copy is a new set (frozenset) of its elements' copies, and the memo keeps one copy of a
# set that a value holds twice.
import copy
from typing import Any

s: Any = {1, 2, (3, 4)}
f: Any = frozenset({5, (6, 7)})
c = copy.copy(s)
print(c == s, c is s, copy.copy(f) is f, copy.copy(f) == f)
c.add(9)
print(len(c), len(s))
d = copy.deepcopy(s)
print(d == s, d is s, copy.deepcopy(f) == f, copy.deepcopy(f) is f)
held: Any = [s, s, {"k": f}]
deep = copy.deepcopy(held)
print(deep == held, deep[0] is deep[1], deep[0] is s, deep[2]["k"] == f, deep[2]["k"] is f)
deep[0].add(10)
print(len(deep[1]), len(s))
shallow = copy.copy(held)
print(shallow[0] is s, shallow[2] is held[2])
