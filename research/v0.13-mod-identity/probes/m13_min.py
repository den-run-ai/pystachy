# pystachy: dynamic-any
from typing import Any

x = int("-9223372036854775808")
m = int("-1")
a: Any = x
b: Any = m
print(x % m, a % b, divmod(a, b)[1])
