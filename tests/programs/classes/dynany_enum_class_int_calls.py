# pystachy: dynamic-any
# An IntEnum, StrEnum or IntFlag class held as an Any value leaves the program's other calls and
# subscripts of Any values compiling (#1940): its members cannot be Any values, so calling or
# subscripting the class through Any is the run-time error of its own case, not every call's
from enum import IntEnum, IntFlag, StrEnum
from typing import Any


class Num(IntEnum):
    ONE = 1
    TWO = 2


class Word(StrEnum):
    A = "a"


class Perm(IntFlag):
    R = 4
    W = 2


def twice(n: int) -> int:
    return n * 2


class Box:
    def __init__(self, v: int) -> None:
        self.v = v

    def __call__(self, k: int) -> int:
        return self.v + k

    def __getitem__(self, k: int) -> int:
        return self.v * k


def main() -> None:
    classes: list[Any] = [Num, Word, Perm]
    for c in classes:
        print(c.__name__, len(c), c is Num)
    g: Any = twice
    print(g(3))
    b: Any = Box(10)
    print(b(5), b[3])
    d: Any = {"a": 1}
    print(d["a"])
    xs: Any = [1, 2, 3]
    print(xs[1], len(xs))
    print(Num(2), Num["ONE"], Word("a"), Perm(6))


main()
