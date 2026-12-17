# pystachy: dynamic-any
from typing import Any

def f(a: Any, b: Any) -> Any:
    return a == b, a != b, a < b, a <= b, a > b, a >= b
print(f(1, 1.0)); print(f("a", "b")); print(f([1, 2], [1, 3])); print(f((1, "x"), (1, "y")))
print(f(float("nan"), float("nan")))
x: Any = float("nan")
print(x == x, x in [x], [x] == [x], [x].count(x))
