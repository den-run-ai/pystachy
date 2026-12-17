# pystachy: dynamic-any
from typing import Any


class L(list):
    def __len__(self) -> int:
        holder.pos = holder.pos + 1
        return 3


class P:
    def __init__(self) -> None:
        self.data: list[int] = L([1, 2, 3])
        self.pos = 5000


holder = P()


def same(label: str, a: Any, b: Any) -> None:
    print(label, a is b, a == b)


def f(p: P) -> None:
    i = p.pos
    n = len(p.data)
    same("after len", i, p.pos)
    print(n, p.pos)


f(holder)
