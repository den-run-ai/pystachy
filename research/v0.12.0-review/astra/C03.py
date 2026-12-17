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


def read(p: Reader) -> int:
    match p:
        case Point():
            return p.x
        case _:
            return p.read()


print(read(Other()))
