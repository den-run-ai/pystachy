# pystachy: dynamic-any
from typing import Any

x: Any = float("1000.25")
m: Any = 1 << 40
r = x % m
q, d = divmod(x, m)
y = x
y %= m
print(r == x, r is x, d is x, y is x)
b: Any = True
print(type(b % m).__name__, b % m is b)
print(type(m % b).__name__, m % b)
