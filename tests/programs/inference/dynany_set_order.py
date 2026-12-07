# pystachy: dynamic-any
# A set of Any values takes another Any value's set or frozenset as CPython's set_merge takes it,
# with one resize before its elements go in, and a dict's keys with one resize and the dict's
# hashes: so set(), frozenset(), update(), union(), | and the other merges give CPython's table,
# and their iteration order, rather than that of the elements added one by one (#775). Before,
# a dict in an Any value was taken as the list of its keys, and the result printed in another order.
from typing import Any

big: Any = set(range(100, 700, 100))
keys: Any = {100: 1, 200: 2, 300: 3, 400: 4, 500: 5, 600: 6}
fz: Any = frozenset(big)
print(big, fz, set(big), frozenset(keys), set(keys))
small: Any = {7}
print(small.union(big), small | big, big | small, small.union(keys), small.symmetric_difference(keys))
grown: Any = set()
grown.update(big)
print(grown)
grown2: Any = {1}
grown2.update(keys)
print(grown2)
typed: set[Any] = set()
typed.update(keys)
print(typed)
typed2: set[Any] = set(keys)
typed3: frozenset[Any] = frozenset(keys)
print(typed2, typed3)
merged: Any = {1}
merged |= big
print(merged)
print(frozenset(fz) is fz, set(big) is big, frozenset(big) == fz, sorted(big - small))
