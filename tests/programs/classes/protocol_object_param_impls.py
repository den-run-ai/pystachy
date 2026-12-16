# A protocol method's parameter annotated object, called through the protocol: each
# implementation takes the argument as object storage (annotated object or Any) or as a
# template parameter (unannotated), whatever its type, as CPython passes it unchecked
from typing import Any, Protocol


class Same(Protocol):
    def same(self, other: object) -> bool: ...


class Point:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y

    def same(self, other: object) -> bool:
        return isinstance(other, Point) and other.x == self.x and other.y == self.y


class Name:
    def __init__(self, s: str) -> None:
        self.s = s

    def same(self, other):
        return isinstance(other, str) and other == self.s


class Bag:
    def __init__(self, items: list[int]) -> None:
        self.items = items

    def same(self, other: Any) -> bool:
        return other == len(self.items)


class Point3(Point):
    def same(self, other: object) -> bool:
        return other == 3


sames: list[Same] = [Point(1, 2), Name("a"), Bag([1, 2]), Point3(0, 0)]
args: list[object] = [Point(1, 2), "a", 2, 3, None, 1.5, [1, 2], (1, 2), True]
for s in sames:
    print([s.same(a) for a in args])
    print(s.same(Point(1, 2)), s.same("a"), s.same(2), s.same(None), s.same(2.0), s.same(other=3))
