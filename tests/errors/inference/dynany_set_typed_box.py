# error: a set[int] cannot become an Any value: its elements are typed, and Any's sets hold Any elements (make it a set[Any] from the start, or copy it)
# pystachy: dynamic-any
# A set of typed elements cannot become an Any value (#775): its table holds ints, which an Any
# view would read as boxes, and a copy would not see what its other holders add (CPython prints
# {1, 2, 'three'} in some order)
from typing import Any

ts = {1, 2}
x: Any = ts
x.add("three")
print(ts)
