# pystachy: dynamic-any
from typing import Any

held: list[int] = []


def keep(x: Any) -> None:
    held.append(id(x))


def same_id(x: Any) -> bool:
    return id(x) == held[0]


def test(n: int) -> None:
    a = n + 5000
    keep(a)
    hits = 0
    i = 0
    while i < 300000:
        hits += same_id(n + 5000)
        i += 1
    print(hits, a > 0)


test(1)
