# pystachy: dynamic-any
from typing import Any

held: list[int] = []
objs: list[Any] = []


def keep(x: Any) -> int:
    held.append(id(x))
    return 0


def test(n: int) -> None:
    a = n + 5000
    keep(a)
    t = 0
    i = 0
    while i < 3000:
        objs.append(n + 5000 + i * 0)
        t += a
        i += 1
    keep(a)
    print(held[0] == held[1], t, a > 0)
    print(sum(1 for o in objs if id(o) == held[0]))


test(1)
