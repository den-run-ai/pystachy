# pystachy: dynamic-any
# type() of an IntEnum, StrEnum or IntFlag member is its class, as the class's name gives it (#1940)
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


def same(x: Any, y: Any) -> bool:
    return x is y


def main() -> None:
    n = Num.ONE
    print(type(n) is Num, type(n) == Num, type(n) is type(Num.TWO))
    print(type(Word.A) is Word, type(Perm.R) is Perm, type(Perm.R) is Num)
    t = type(n)
    print(t.__name__, t.__qualname__, same(t, Num), len(t))
    print(isinstance(n, type(n)), isinstance(Num.TWO, t), isinstance(Word.A, t))
    print(isinstance(Perm.R, type(Perm.W)), isinstance(Num.ONE, type(Word.A)))
    ts: list[Any] = [type(Num.TWO), type(Word.A), type(Perm.W)]
    print([x.__name__ for x in ts], ts[0] is Num)


main()
