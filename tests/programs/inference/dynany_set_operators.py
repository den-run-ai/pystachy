# pystachy: dynamic-any
# Operators of sets and frozensets held in Any values (#775): |, &, - and ^ make a new set of the
# left operand's type; their in-place forms change a set itself, which every alias sees, and
# rebind a frozenset's name to a new one; comparisons are equality of elements, also between a
# set and a frozenset, and orderings are subset and superset tests. Other operand types raise
# CPython's TypeError.
from typing import Any

s: Any = {1, 2, 3}
t: Any = {3, 4}
f: Any = frozenset({2, 3, 4})
print(s | t, s & t, s - t, s ^ t)
print(f | s, f & s, f - s, f ^ s, s | f, s - f)
print(type(f | s).__name__, type(s | f).__name__, type(f & t).__name__, type(t ^ f).__name__)
print(s - s, s ^ s, s & s, (s | s) is s, s)
print(s == {3, 2, 1}, s == frozenset({1, 2, 3}), f == {2, 3, 4}, s != t, s == [1, 2, 3], s != (1, 2, 3))
print(s == {1.0, 2.0, 3.0}, {True, 2, 3} == s, s == s, f != f, s == {}, f == frozenset([4, 3, 2]))
print(s < {1, 2, 3, 4}, s < s, s <= s, s > {1}, s >= {1, 9}, {2, 3} < f, f > {2}, f >= s)
print({1} < s < {1, 2, 3, 4}, sorted([{1, 2}, {1}, {3}], key=len), [s] == [{1, 2, 3}], s in [t, s])
lst: Any = [1]
one: Any = 1
for k in range(9):
    try:
        if k == 0:
            print(s | lst)
        elif k == 1:
            print(lst | s)
        elif k == 2:
            print(s & one)
        elif k == 3:
            print(s + t)
        elif k == 4:
            print(s * 2)
        elif k == 5:
            print(2 * f)
        elif k == 6:
            print(s < lst)
        elif k == 7:
            print(f >= one)
        else:
            print(s - "a")
    except TypeError as e:
        print("TypeError:", e)
for k in range(4):
    try:
        if k == 0:
            s |= lst
        elif k == 1:
            s += t
        elif k == 2:
            s *= 2
        else:
            f -= lst
    except TypeError as e:
        print("TypeError:", e)
alias: Any = s
s |= t
print(s, alias is s, alias)
s &= {2, 3, 4, 9}
print(s, alias is s)
s -= {9, 2}
print(s, alias is s)
s ^= {3, 7}
print(s, alias is s, alias)
s |= s
s ^= frozenset({4})
print(s, alias is s)
s -= s
print(s, alias is s, len(alias))
old: Any = f
f |= {9}
print(f, old, f is old)
f -= {2}
f &= {3, 9, 10}
f ^= {3}
print(f, old, type(f).__name__)
