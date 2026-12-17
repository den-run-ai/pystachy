# pystachy: dynamic-any
from typing import Any

x = int("1000")
a: Any = x
r = range(x, int("-9223372036854775808"), -1)
first: Any = next(iter(r))
item: Any = r[0]
print(first is a, item is a)
