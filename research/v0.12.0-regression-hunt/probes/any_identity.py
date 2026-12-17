# pystachy: dynamic-any
from typing import Any

def box(v: Any) -> Any:
    return v
x: int = int("1000000007")
y: int = x
z: int = x + 0
print(box(x) is box(y), box(x) is box(z), box(x) == box(z))
xs: list[int] = [x, z]
print(box(xs[0]) is box(x), box(xs[1]) is box(x))
f: float = float("1e300")
g: float = f
print(box(f) is box(g), box(f * 1.0) is box(f))
n: float = float("nan")
ns: list[float] = [n]
print(n in ns, ns.count(n), ns == [n], box(n) in [box(n)])
