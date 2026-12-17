# pystachy: dynamic-any
from typing import Any


class P:
    def __init__(self, pos: int, data: list[int]) -> None:
        self.pos = pos
        self.data = data


class MutatingList(list[int]):
    def __len__(self) -> int:
        p.pos = p.pos + 0
        return 0


def same(a: Any, b: Any) -> None:
    print(a is b, a == b)


def test(obj: P) -> None:
    x = obj.pos
    n = len(obj.data)
    same(x, obj.pos)
    print(n)


data: Any = MutatingList()
p = P(int("1000"), data)
test(p)
