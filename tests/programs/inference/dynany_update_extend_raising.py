# pystachy: dynamic-any
# set.update(), set.difference_update() and list.extend() by an Any iterator take each item as it
# comes, as CPython does: the items before a raise stay. A list's, a tuple's, a set's and a dict's
# items are taken as before.
from typing import Any, Iterator


def gen() -> Iterator[int]:
    yield 1
    yield 2
    raise ValueError("stop")


it: Any = gen()
a: Any = set()
try:
    a.update(it)
except ValueError as e:
    print("ValueError", e)
print(sorted(a))
it = gen()
d: Any = {1, 2, 5}
try:
    d.difference_update(it)
except ValueError:
    pass
print(sorted(d))
it = gen()
b: Any = []
try:
    b.extend(it)
except ValueError:
    pass
print(b)
it = gen()
sa: set[Any] = set()
try:
    sa.update(it)
except ValueError:
    pass
print(sorted(sa))
fast: Any = set()
fast.update([3, 1], (2,), {7}, {8: 0}, "x")
print(sorted(fast, key=str))
fast.difference_update((1,), [2], {3: 0}, "x")
print(sorted(fast))
