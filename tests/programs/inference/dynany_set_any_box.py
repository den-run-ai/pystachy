# pystachy: dynamic-any
# A set of Any values becomes an Any value without a copy, however its elements were typed before
# (#775; this was rejected before, #1591): the box holds the same set, and both see its changes.
from typing import Any

s: set[Any] = {1, "a"}
x: Any = s
x.add(2.5)
print(len(x), x is s, len(s), 2.5 in s)
