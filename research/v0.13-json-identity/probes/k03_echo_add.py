# pystachy: dynamic-any
from typing import Any


class Echo(int):
    def __add__(self, other: int) -> int:
        return other


def same(a: Any, b: Any) -> None:
    print(a is b, a == b)


def test(a: int, operand: int) -> None:
    x = a
    same(operand + x, a)


v: Any = Echo(1)
test(int("1000"), v)
