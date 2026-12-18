# error: 'Reader' object has no attribute 'x'
# A class pattern's narrowing of an attribute subject ends where its case stores the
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
                self.r = Other()
                return self.r.x
        return -1


print(Holder(Point(3)).get())
