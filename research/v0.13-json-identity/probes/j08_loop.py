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
    start = i
    while i < 6000:
        if p.data[i % 3000] == 32:
            break
        i += 1
    same("loop start", start, p.pos)
    same("loop i", i, p.pos)
    c = 0
    while c < 3:
        c += 1
        j = i
    same("loop copy", j, p.pos)


f(P(5000))
