# A class pattern narrows a Protocol subject in a function whose return type is inferred, as in
# one whose return is annotated: its local, its as capture and an attribute it was read from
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

    def get(self):
        match self.r:
            case Point():
                return self.r.x
        return self.r.read()

    def each(self):
        # (a generator: the narrowing ends at a yield, where other code may store the attribute)
        match self.r:
            case Point():
                yield self.r.x
                yield self.r.read()


def plain(r: Reader):
    match r:
        case Point():
            return r.x
        case _:
            return r.read()


def captured(r: Reader):
    match r:
        case Point() as q:
            return q.x * 10
    return -1


def label(r: Reader):
    match r:
        case Point():
            return f"point {r.x} {r.read()}"
    return "other"


print(plain(Point(3)), plain(Other()))
print(captured(Point(3)), captured(Other()))
print(label(Point(3)), label(Other()))
print(Holder(Point(4)).get(), Holder(Other()).get())
print(list(Holder(Point(5)).each()), list(Holder(Other()).each()))
