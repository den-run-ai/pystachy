# error: protocol_ifexp_missing.py:20: error: 'Nope' object has no method 'read' (making the table of Nope as Reader (for read)
from typing import Protocol


class Reader(Protocol):
    def read(self) -> int: ...


class Point:
    def read(self) -> int:
        return 7


class Nope:
    def write(self) -> int:
        return 0


def make(n: int) -> Reader:
    return Point() if n > 0 else Nope()


print(make(1).read(), make(0).read())
