# pystachy: dynamic-any
# A list of lists that never holds a list subclass object keeps crossing into Any by a slice
# assignment, where another list of lists holds one (#1804's storage by type).
from typing import Any


class S(list[int]):
    pass


def keep(a: list[list[int]]) -> None:
    a.append(S())


held: list[list[int]] = [[1]]
keep(held)
items: list[int] = [1, 2]
source: list[list[int]] = [items, [3]]
outer: Any = []
outer[:] = source
outer[0].append(4)
print(outer, outer[0] is items, items, len(held))
