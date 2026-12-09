# error: a builtin function or method as an Any value is not supported yet (<built-in method append of list object>)
# pystachy: dynamic-any
# A method bound to a typed list[int] is not an Any value: its items' layout is not Any's.
from typing import Any

xs: list[int] = [1]
f: Any = xs.append
f(2)
print(xs)
