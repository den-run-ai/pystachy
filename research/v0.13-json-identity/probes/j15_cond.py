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


def f(p: P, flag: bool) -> None:
    i = p.pos
    k = i + 1
    j = i if flag else k
    same("cond", j, p.pos)
    m = flag and i
    same("and", m, p.pos)
    n = (not flag) or i
    same("or", n, p.pos)


f(P(5000), True)
