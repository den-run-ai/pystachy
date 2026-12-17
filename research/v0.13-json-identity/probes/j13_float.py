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
    a = p.x
    b = a
    c = a + 0.0
    same("float copy", b, p.x)
    same("float add", c, p.x)
    p.x = b
    same("float back", b, p.x)


f(P(5000))
