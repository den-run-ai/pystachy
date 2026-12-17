# A class pattern that matches a Protocol subject narrows the subject's local and an as
# capture to the class in its case, as isinstance() does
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


def plain(p: Reader) -> int:
    match p:
        case Point():
            return p.x
        case _:
            return p.read()


def captured(p: Reader) -> int:
    match p:
        case Point() as q:
            return q.x
        case _:
            return p.read()


def guarded(ps: list[Reader]) -> int:
    t = 0
    for p in ps:
        match p:
            case Point() if p.read() > 1:
                t += p.x
            case _:
                t += p.read() * 0
    return t


print(plain(Other()), plain(Point(3)))
print(captured(Other()), captured(Point(3)))
print(guarded([Point(1), Other(), Point(4), Point(7)]))
