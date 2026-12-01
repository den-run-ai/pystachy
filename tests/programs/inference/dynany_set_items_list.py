# pystachy: dynamic-any
# a list comprehension of a set's items can become an Any value, whatever their type: the copy
# that the diagnostic for a set of typed elements advises (#775, #1591)
from typing import Any

s: set[Any] = {1, "a"}
f: frozenset[int] = frozenset([3, 1, 2])
t: set[str] = {"q", "p"}
x: Any = [v for v in s]
y: Any = [v for v in f]
z: Any = [v for v in t]
print(len(x), len(y), len(z), 1 in x, "a" in x, 2 in y, "p" in z, "r" in z)
