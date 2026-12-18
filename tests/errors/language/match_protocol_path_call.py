# error: 'Reader' object has no attribute 'x'
# A class pattern's narrowing of an attribute subject ends at a call, which may store the
# attribute (CPython raises AttributeError for Other)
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

    def get(self) -> int:
        match self.r:
            case Point():
                swap(self)
                return self.r.x
        return -1


def swap(h: Holder) -> None:
    h.r = Other()


print(Holder(Point(3)).get())
