# error: 'Reader' object has no attribute 'x'
# A class pattern's narrowing of a module variable ends where module code stores it
# (CPython raises AttributeError for Other)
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


p: Reader = Point(3)
match p:
    case Point():
        p = Other()
        print(p.x)
