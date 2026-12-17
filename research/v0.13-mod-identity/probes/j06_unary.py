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
    i = p.pos
    j = +i
    same("plus", j, p.pos)
    k = -i
    m = -k
    same("negneg", m, p.pos)
    n = i - 0
    same("sub0", n, i)


f(P(5000))
