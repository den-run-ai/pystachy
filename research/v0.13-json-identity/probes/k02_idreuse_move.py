# pystachy: dynamic-any
from typing import Any

held: list[int] = []


def token(x: Any) -> int:
    return id(x)


def keep(x: Any) -> int:
    held.append(id(x))
    return 0


def test(n: int) -> None:
    a = n + 5000
    keep(a)
    s = 0
    i = 0
    while i < 20000:
        s += token(n + 5000 + i * 0) == held[0]
        i += 1
    print(s, a > 0)


test(1)
