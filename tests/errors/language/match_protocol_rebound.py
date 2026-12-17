# error: 'Reader' object has no attribute 'x'
# A class pattern does not narrow a Protocol subject's local that an earlier case's guard
# bound again: p no longer holds the subject (CPython raises AttributeError for Other).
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


def f(p: Reader) -> int:
    match p:
        case _ if (p := Other()) is None:
            return -1
        case Point():
            return p.x
        case _:
            return p.read()


print(f(Point(3)))
