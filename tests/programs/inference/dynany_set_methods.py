# pystachy: dynamic-any
# The methods of sets and frozensets held in Any values (#775), run as typed code's set of Any
# values runs them: an argument that is another Any value is a set's or frozenset's table, a
# dict's keys, or any other iterable's items, as CPython takes them; KeyError, arity and keyword
# errors are CPython's, and a frozenset has no method that would change it.
from typing import Any

s: Any = {1, 2, 3}
t: Any = {3, 4}
f: Any = frozenset({2, 3, 4})
lst: Any = [4, 5]
dct: Any = {10: "a", 3: "b"}
print(s.union(t), s.union(lst), s.union(t, lst, f, (0, 1)), s.union(), s.union(dct))
print(s.intersection(t), s.intersection([3, 1, 9]), s.intersection(f, t), s.intersection(), s.intersection(dct))
print(s.difference(t), s.difference([1]), s.difference(t, [1]), s.difference(), s.difference(dct))
print(s.symmetric_difference(t), s.symmetric_difference([1, 9]), s.symmetric_difference(dct))
print(s.issubset([1, 2, 3, 4]), s.issubset(t), s.issuperset([1, 2]), s.issuperset({1}), s.isdisjoint(lst), s.isdisjoint(t))
print(s.union(v * 10 for v in [1, 2]), s.issuperset([1, 2]), s.isdisjoint((7, 8)))
print(f.union(s), f.intersection(s), f.difference([2]), f.symmetric_difference(t), f.issubset([1, 2, 3, 4, 5]), type(f.union()).__name__)
print(s.copy(), s.copy() is s, s.copy() == s, f.copy() is f, type(f.copy()).__name__)
c: Any = s.copy()
c.add(4)
c.add(1)
c.discard(2)
c.discard(9)
print(c, s)
c.remove(3)
print(c)
c.update(t, lst, (6,))
print(c)
c.update()
c.difference_update([1], {6})
print(c)
c.intersection_update([4, 5, 7], (0, 1, 2, 3, 4))
print(c)
c.symmetric_difference_update({4, 8})
print(c)
c.symmetric_difference_update(c)
print(c)
p: Any = {5, 3, 1, 9}
print(p.pop(), p.pop(), p)
p.clear()
print(p, len(p))
errors: list[Any] = []
for k in range(12):
    try:
        if k == 0:
            p.pop()
        elif k == 1:
            s.remove(42)
        elif k == 2:
            f.add(1)
        elif k == 3:
            s.add()
        elif k == 4:
            s.pop(1)
        elif k == 5:
            s.union(x=1)
        elif k == 6:
            f.issubset()
        elif k == 7:
            s.nosuch()
        elif k == 8:
            s.update(1)
        elif k == 9:
            s.add([1])
        elif k == 10:
            f.update(s)
        else:
            s.isdisjoint(1, 2)
    except (KeyError, AttributeError, TypeError) as e:
        print(type(e).__name__, e)
print(s, f)
