# pystachy: dynamic-any
from typing import Any


class EchoIndex(list[int]):
    def __getitem__(self, index: Any) -> Any:
        return index


def same(a: Any, b: Any) -> None:
    print(a is b, a == b)


def test(a: int, values: list[int]) -> None:
    x = a
    same(values[x], a)


v: Any = EchoIndex()
test(int("1000"), v)
