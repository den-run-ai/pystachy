# pystachy: dynamic-any
# A typed set of Any values takes another Any value in its methods and in-place operators, as the
# box's set does (#775): another set's or frozenset's table, a dict's keys, any other iterable's
# items, which a typed iterable gives as boxes; |= and the others change the set itself, with
# CPython's TypeError for an operand that is no set. A set looked up in a typed set of ints is
# found in none, as CPython looks it up as a frozenset.
from typing import Any

x: set[Any] = {1, 2}
other: Any = {2, 3}
fz: Any = frozenset({4})
lst: Any = [5]
x |= other
x |= fz
print(x)
x -= other
x ^= fz
print(x)
x &= {1, 9}
print(x)
for k in range(2):
    try:
        if k == 0:
            x |= lst
        else:
            x -= lst
    except TypeError as err:
        print("TypeError:", err)
x.update(other, fz, range(3), "ab")
print(len(x), 2 in x, "a" in x, 4 in x)
y: set[Any] = set()
y.update(range(100, 700, 100))
z: set[Any] = set()
z.update(y)
print(y, z, y == z)
ints = {1, 2, 3}
q: Any = {1}
print(q in ints, q not in ints)
ints.discard(q)
try:
    ints.remove(q)
except KeyError as err:
    print("KeyError", err)
print(ints)
