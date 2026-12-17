# pystachy: dynamic-any
from typing import Any


def same(a: Any, b: Any) -> bool:
    return a is b


def test(x: int) -> None:
    y = x
    z = x + 0
    w = x - 0
    u = -x
    print(same(y, x), same(z, x), same(w, x), same(u, -x), same(x + 0, y))


for s in ["0", "1", "-5", "-6", "255", "256", "257", "1000"]:
    test(int(s))
b = True
print(same(b + 0, b), type(b + 0).__name__)
f = float("1000.5")
g = f
print(same(f - 0.0, g), same(f + 0.0, g), same(-f, g), same(g, f))
