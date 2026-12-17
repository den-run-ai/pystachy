# Protocol subjects whose class patterns already compiled as CPython runs them, beside
# isinstance() narrowing and an object subject
from dataclasses import dataclass
from typing import Protocol


class Reader(Protocol):
    def read(self) -> int: ...


@dataclass
class Point:
    x: int

    def read(self) -> int:
        return self.x


class Other:
    def read(self) -> int:
        return 7


def constant(p: Reader) -> int:
    match p:
        case Point():
            return 100
        case _:
            return p.read()


def field(p: Reader) -> int:
    match p:
        case Point(x=v):
            return v + 100
        case _:
            return p.read()


def tested(p: Reader) -> int:
    if isinstance(p, Point):
        return p.x
    return p.read()


def anything(o: object) -> int:
    match o:
        case Point():
            return 1
        case _:
            return 0


print(constant(Other()), constant(Point(3)))
print(field(Other()), field(Point(3)))
print(tested(Other()), tested(Point(3)))
print(anything(Other()), anything(Point(3)))
