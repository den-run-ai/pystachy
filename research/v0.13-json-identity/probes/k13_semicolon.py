# pystachy: dynamic-any
from typing import Any


def same(a: Any, b: Any) -> None:
    print(a is b)


def test(a: int) -> None:
    x = a; y = x; x = x + 0; same(y, a)


test(int("1000"))
