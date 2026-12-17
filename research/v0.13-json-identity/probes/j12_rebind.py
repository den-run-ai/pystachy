# pystachy: dynamic-any
from typing import Any


class P:
    def __init__(self, pos: int) -> None:
        self.data: bytes = b" " * 3000
        self.pos = pos
        self.x = 2.5


kept: list[Any] = []


def same(label: str, a: Any, b: Any) -> None:
    print(label, a is b, a == b)


def f(p: P) -> None:
    x = p.pos
    x = 7000
    same("rebound", x, p.pos)
    x = p.pos
    same("again", x, p.pos)
    p.pos = x
    same("stored", x, p.pos)
    for _ in range(3):
        x = p.pos
        x = x + 1
        p.pos = x
    same("loop", x, p.pos)


f(P(5000))
