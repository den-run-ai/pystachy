# pystachy: dynamic-any
from typing import Any


class P:
    def __init__(self, pos: int) -> None:
        self.pos = pos


def same(a: Any, b: Any) -> None:
    print(a is b, a == b)


def test(p: P, v: int) -> None:
    x = p.pos
    same(x, p.pos)
    match v:
        case x:
            pass
    same(x, p.pos)
    p.pos = x
    same(x, p.pos)


test(P(int("1000")), int("1000"))
