# Special methods whose parameter is annotated object, called through a protocol: == and in pass
# any value to each implementation, builtin lists among them
from typing import Protocol


class Eq(Protocol):
    def __eq__(self, other: object) -> bool: ...


class Has(Protocol):
    def __contains__(self, x: object) -> bool: ...


class Point:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Point):
            return NotImplemented
        return self.x == other.x and self.y == other.y


class Name:
    def __init__(self, s: str) -> None:
        self.s = s

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Name) and other.s == self.s or other == self.s


class Bag:
    def __init__(self, items: list[int]) -> None:
        self.items = items

    def __contains__(self, x: object) -> bool:
        return isinstance(x, int) and x in self.items


class Words:
    def __contains__(self, x: object) -> bool:
        return isinstance(x, str) and x.startswith("w")


eqs: list[Eq] = [Point(3, 4), Name("b")]
for e in eqs:
    print(e == Point(3, 4), e == "b", e == 3, e != Point(3, 4), e == None)
hs: list[Has] = [Bag([1, 2, 3]), Words(), [1, "w", 2.5], ["w", "x"]]
for h in hs:
    print(1 in h, "w" in h, "wolf" in h, None in h, 2.5 in h, 4 not in h)
