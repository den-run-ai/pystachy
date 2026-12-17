# The narrowing of a Protocol subject's local by a class pattern ends where the local is
# bound again: in the case's body, in its guard, or in an earlier case's guard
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


def body(p: Reader) -> int:
    match p:
        case Point():
            t = p.x
            p = Other()
            return t * 10 + p.read()
        case _:
            return p.read()


def guard(p: Reader) -> int:
    match p:
        case Point() if (p := Other()).read() > 0:
            return p.read()
        case _:
            return -1


def earlier(p: Reader) -> int:
    match p:
        case Other() if (p := Point(5)).x < 0:
            return -1
        case _ if (p := Other()) is None:
            return -2
        case Point():
            return p.read()
        case _:
            return p.read() + 100


print(body(Other()), body(Point(3)))
print(guard(Other()), guard(Point(3)))
print(earlier(Other()), earlier(Point(3)))
