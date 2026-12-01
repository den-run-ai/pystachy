# pystachy: dynamic-any
# A set of Any values takes a dict held in an Any value as CPython takes a dict: its keys with
# their hashes, after one resize for them all (set_update_internal). Before, the dict was taken as
# the list of its keys, added one by one, and set(d), frozenset(d), update(d) and
# symmetric_difference(d) gave another table, which printed its elements in another order.
from typing import Any

keys: Any = {100: 1, 200: 2, 300: 3, 400: 4, 500: 5, 600: 6}
a: set[Any] = set(keys)
b: frozenset[Any] = frozenset(keys)
c: set[Any] = set()
c.update(keys)
d: set[Any] = {1, 2, 3}
print(a, b, c, d.symmetric_difference(keys), d.union(keys))
d.symmetric_difference_update(keys)
print(d, d.difference(keys), d.issuperset(keys))
