# pystachy: dynamic-any
# isinstance() of a value and an enum class held as an Any value, its EnumType object: whether
# the value is a member of that class, as CPython answers (#1940)
from enum import Enum, IntEnum, StrEnum
from typing import Any


class Color(Enum):
    RED = 1
    GREEN = 2


class Shape(Enum):
    SQUARE = 1


class Num(IntEnum):
    ONE = 1


class Word(StrEnum):
    A = "a"


class Foo:
    pass


def main() -> None:
    k: Any = Color
    s: Any = Shape
    q: Any = Num
    w: Any = Word
    f: Any = Foo
    print(isinstance(Color.RED, k), isinstance(Color.GREEN, s))
    print(isinstance(Shape.SQUARE, k), isinstance(Shape.SQUARE, s))
    print(isinstance(Foo(), k), isinstance(1, k), isinstance("RED", k), isinstance(None, k))
    print(isinstance(Num.ONE, q), isinstance(1, q), isinstance(Color.RED, q))
    print(isinstance(Word.A, w), isinstance("a", w), isinstance(Num.ONE, w))
    print(isinstance(Foo(), f), isinstance(Color.RED, f))
    print(isinstance(Color.RED, type(Shape.SQUARE)), isinstance(Shape.SQUARE, type(Shape.SQUARE)))
    held: list[Any] = [Color, Shape, Num, Foo]
    print([isinstance(Color.GREEN, c) for c in held])


main()
