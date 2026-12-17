# pystachy: dynamic-any
from typing import Any

def total(xs: list[int]) -> int:
    return sum(xs)


def label(x: str) -> str:
    return "<" + x + ">"


a: Any = 5
b: Any = "q"
c: Any = 2.5
n: int = a
s: str = b
f: float = c
print(n + 1, label(s), f * 2, label(b), total([a, a]))
