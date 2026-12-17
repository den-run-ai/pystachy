# pystachy: dynamic-any
from typing import Any


class Echo:
    def __add__(self, other: int) -> int:
        return other


def test(a: int) -> None:
    operand: Any = 0

    def inner(value: Any = (operand := Echo())) -> None:
        pass

    x = a
    print((operand + x) is a)


test(int("1000"))
