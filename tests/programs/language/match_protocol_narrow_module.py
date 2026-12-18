# A class pattern narrows a Protocol subject read from a module variable in module code, while
# nothing can have stored it since: no call and no store to a module variable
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


p: Reader = make(3)
match p:
    case Point():
        print(p.x)
    case _:
        print(p.read())

q = make(0)
match q:
    case Point():
        print(q.x)
    case _:
        print("other", q.read())

for n in [4, 0, 5]:
    r = make(n)
    match r:
        case Point():
            print(r.x, r.x * 2)
        case Other():
            print("other", r.read())

if len("ab") > 1:
    match p:
        case Other():
            print("other")
        case Point():
            print(p.x + p.read())
