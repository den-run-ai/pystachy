# pystachy: dynamic-any
from typing import Any

kept: list[Any] = []


class Watch(int):
    def __eq__(self, other: object) -> bool:
        kept.append(other)
        return True

    def __hash__(self) -> int:
        return 1


def same(a: Any, b: Any) -> None:
    print(a is b)


def test(a: int, w: int) -> None:
    x = a
    if w == x:
        same(kept[0], a)


v: Any = Watch(1)
test(int("1000"), v)
