# pystachy: python-int
# pystachy: dynamic-any
# x in t and t.index(x) for a promoting int x and a tuple with Any items (#2259): each item is
# x or equals it, as the item's own value decides, x past 64 bits too
from typing import Any


class Two:
    def __eq__(self, other: object) -> bool:
        print("Two.__eq__", other)
        return other == 2


def has(x: int, t: tuple[Any, Any]) -> bool:
    return x in t


def lacks(x: int, t: tuple[Any, Any]) -> bool:
    return x not in t


def index(x: int, t: tuple[Any, Any, int]) -> int:
    return t.index(x)


big = 2 ** 70
print(has(2, (1, 2)), has(2, ("a", 2.0)), has(big, (1, big)), has(big, (1, "x")), has(big, (None, float(big))), has(1, (True, None)))
print(lacks(2, (1, 2)), lacks(big + 1, (1, big)), lacks(big, ([big], big)))
print(index(2, (1, 2, 2)), index(big, ("a", big, big)), index(7, ("a", 2.5, 7)))
print(has(2, (Two(), 2)), has(3, (Two(), 2)), has(big, (Two(), big)))
