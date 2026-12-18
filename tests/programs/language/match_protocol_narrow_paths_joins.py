# A class pattern narrows an attribute, a function's local whose return is inferred and a
# module variable only where the code needs that to compile: code that compiles without it
# keeps the Protocol's type, which a display joins with another value of the Protocol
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


class Holder:
    def __init__(self, r: Reader) -> None:
        self.r = r

    def listed(self, q: Reader) -> int:
        match self.r:
            case Point():
                return [self.r, q][0].read() + [self.r, q][1].read()
        return -1


def inferred(p: Reader, q: Reader):
    match p:
        case Point():
            return [p, q][0].read() * 1000 + [p, q][1].read()
    return -1


p: Reader = Point(3)
q: Reader = Other()
match p:
    case Point():
        print([p, q][0].read(), [p, q][1].read())

print(Holder(Point(4)).listed(Other()), Holder(Other()).listed(Point(5)))
print(inferred(Point(6), Other()), inferred(Other(), Point(7)))
