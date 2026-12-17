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
    d = {j: 1}
    same("dict key", next(iter(d)), p.pos)
    s = [j, i]
    same("list items", s[0], s[1])


f(P(5000))
