# pystachy: dynamic-any
from typing import Any

def apply(f: Any, *args: Any) -> Any:
    return f(*args)


def add(a: int, b: int) -> int:
    return a + b


print(apply(add, 1, 2), apply(len, [1, 2, 3]), apply(lambda s: s * 2, "ab"), apply(max, 3, 9, 4))
fs: list[Any] = [abs, str, float]
print([f(-2) for f in fs])
