# A class pattern narrows a Protocol local only where its function needs that to compile: one that
# compiles without it keeps the Protocol's type, which a display or conditional joins with
# another value of the Protocol
from typing import Protocol


class Reader(Protocol):
    def read(self) -> int: ...


class Point:
    def __init__(self, x: int) -> None:
        self.x = x

    def read(self) -> int:
        return self.x


class Other:
    def read(self) -> int:
        return 9


def listed(p: Reader, q: Reader) -> int:
    match p:
        case Point():
            return [p, q][0].read() + [p, q][1].read()
    return -1


def mapped(p: Reader, q: Reader) -> int:
    match p:
        case Point():
            return {0: p, 1: q}[1].read()
    return -1


def chosen(p: Reader, q: Reader, first: bool) -> int:
    match p:
        case Point():
            return (p if first else q).read()
    return -1


def narrowed(p: Reader) -> int:
    match p:
        case Point():
            return p.x
    return -1


print(listed(Point(3), Other()), listed(Other(), Point(4)))
print(mapped(Point(3), Other()), mapped(Point(3), Point(5)))
print(chosen(Point(3), Other(), True), chosen(Point(3), Other(), False))
print(narrowed(Point(7)), narrowed(Other()))
