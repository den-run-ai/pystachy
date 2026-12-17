# pystachy: dynamic-any
from typing import Any

def same(a: Any, b: Any) -> bool:
    return a is b


x: Any = [1]
y: Any = x
z: Any = [1]
n: Any = None
print(same(x, y), same(x, z), x == z, same(n, None), n is None, x is not None)
t: Any = (1, 2)
u: Any = t
print(t is u, t == (1, 2), same(t, u))
