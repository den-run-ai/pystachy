# pystachy: dynamic-any
from typing import Any


class P:
    def __init__(self, pos: Any) -> None:
        self.pos = pos


def same(a: Any, b: Any) -> None:
    print(a is b, a == b)


def walk(p, step):
    x = p.pos
    y = x
    x = x + step
    same(y, p.pos)
    p.pos = x
    same(x, p.pos)
    return y


walk(P(int("1000")), 1)
walk(P(float("1000.5")), 1.5)
walk(P(int("2000")), 0)
