# pystachy: dynamic-any
from typing import Any


class P:
    def __init__(self, pos: int) -> None:
        self.pos = pos


def same(a: Any, b: Any) -> None:
    print(a is b, a == b)


def test(p: P) -> None:
    x = p.pos
    x, y = (x + 0, 1)
    same(x, p.pos)
    print(y)


test(P(int("1000")))
