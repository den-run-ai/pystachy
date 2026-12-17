# pystachy: dynamic-any
from typing import Any


class Sticky(int):
    def __neg__(self) -> int:
        return self


def same(a: Any, b: Any) -> None:
    print(a is b)


def test(a: int) -> None:
    x = a
    same(-x, a)


v: Any = Sticky(1000)
test(v)
