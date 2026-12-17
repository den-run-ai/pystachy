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
    j = i
    if j > 0 and j < 100000:
        kept.append(j)
    same("kept", kept[-1], p.pos)
    k = j
    print(k + 1)
    same("print arg", k, i)


f(P(5000))
