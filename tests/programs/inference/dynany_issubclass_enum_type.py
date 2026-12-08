# pystachy: dynamic-any
# issubclass() of the type of an enum class, CPython's EnumType, which derives from type: named,
# held as an Any value, and read from an enum class held as one
from enum import Enum, Flag
from typing import Any


class Color(Enum):
    RED = 1


class Perm(Flag):
    R = 1


class P:
    pass


def main() -> None:
    c: Any = Color
    t: Any = type
    for k in [Color, Perm, P]:
        print(issubclass(type(k), type), issubclass(type(k), t), issubclass(type(k), object))
    print(issubclass(type(c), type), issubclass(type(c), t), issubclass(type(c), (int, type)))
    print(issubclass(type(Color.RED), type), issubclass(type(Color.RED), t))


main()
