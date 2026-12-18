# pystachy: dynamic-any
# A read of an int field whose object is not an attribute path (a module variable's) stores that
# number's identity box, and changes no attribute or variable: an isinstance() test of an
# attribute still narrows the reads of it after that read
from dataclasses import dataclass
from typing import Any, Protocol


class Reader(Protocol):
    def read(self) -> int: ...


@dataclass
class Point:
    x: int

    def read(self) -> int:
        return self.x + 100


class Other:
    def read(self) -> int:
        return 7


def make(n: int) -> Reader:
    if n > 0:
        return Point(n)
    return Other()


ORIGIN = Point(40)


class Holder:
    def __init__(self, r: Reader) -> None:
        self.r = r

    def tested(self) -> int:
        if isinstance(self.r, Point):
            a = ORIGIN.x
            return self.r.x + a + self.r.x
        return self.r.read()


print(Holder(make(3)).tested(), Holder(make(0)).tested())
big = Point(10 ** 9)
first: Any = big.x
second: Any = big.x
print(first is second, first == second)
