# pystachy: dynamic-any
# A frozenset(), set() or set display that is an argument where an Any value is expected holds Any
# values from the start, so it becomes an Any value (#775; a frozenset[int] could not, #1591).
from typing import Any


def size(x: Any) -> int:
    return len(x)


print(size(frozenset([1, 2, 3])), size({4, 5}), size(set()), size({v for v in range(3)}), size(frozenset({1, 2})))
