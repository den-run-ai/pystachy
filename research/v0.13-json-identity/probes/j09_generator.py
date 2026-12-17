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


def gen(p: P) -> Any:
    i = p.pos
    j = i
    yield 1
    i += 1
    yield j


p = P(5000)
g = gen(p)
next(g)
v = next(g)
same("generator", v, p.pos)
