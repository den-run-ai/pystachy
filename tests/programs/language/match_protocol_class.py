# A Protocol subject's class is the class of the object it holds. Read the fields of that
# object only after the class test succeeds, including for a subject that may be None.
from dataclasses import dataclass
from typing import Protocol


class HasValue(Protocol):
    def value(self) -> int: ...


class Point:
    __match_args__ = ("x", "y")

    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y

    def value(self) -> int:
        return self.x + self.y


@dataclass
class Count:
    n: int

    def value(self) -> int:
        return self.n


def choose(p: HasValue) -> bool:
    match p:
        case Point():
            return True
    return False


def select(p: HasValue | None) -> int:
    match p:
        case Point(x, y=0):
            return x
        case Count(n):
            return n
        case None:
            return -1
    return -2


print(choose(Point(1, 2)), choose(Count(3)))
print(select(Point(42, 0)), select(Point(1, 2)), select(Count(7)), select(None))
