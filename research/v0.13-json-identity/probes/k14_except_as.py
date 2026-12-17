# pystachy: dynamic-any
from typing import Any


class P:
    def __init__(self, pos: Any) -> None:
        self.pos = pos


def same(a: Any, b: Any) -> None:
    print(a is b, a == b)


def test(p: P) -> None:
    x: Any = p.pos
    same(x, p.pos)
    try:
        raise ValueError(1)
    except ValueError as x:
        print(type(x).__name__)
    x = p.pos + 0
    same(x, p.pos)


test(P(int("1000")))
