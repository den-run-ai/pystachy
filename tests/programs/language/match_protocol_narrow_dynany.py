# pystachy: dynamic-any
# A class pattern narrows a Protocol subject read from an attribute or a module variable in a
# program that uses dynamic Any too, where a read of an int field stores that number's identity
# box, which changes no attribute or variable (dynany_narrow_after_snapshot.py)
from dataclasses import dataclass
from typing import Protocol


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

    def matched(self) -> int:
        match self.r:
            case Point():
                b = ORIGIN.x
                return self.r.x * 1000 + b + self.r.x
            case _:
                return -self.r.read()


print(Holder(make(4)).matched(), Holder(make(0)).matched())

p = make(5)
match p:
    case Point():
        print(p.x, p.x * 2, ORIGIN.x + p.x)
    case _:
        print(p.read())

for n in [6, 0, 7]:
    q = make(n)
    match q:
        case Point():
            print(q.x, q.x * 3)
        case Other():
            print("other", q.read())
