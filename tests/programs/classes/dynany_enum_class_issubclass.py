# pystachy: dynamic-any
# issubclass() of an enum class held as an Any value (its EnumType object): named classes,
# builtin classes, tuples and class objects as values, as CPython's enum classes derive from them.
from enum import Enum, Flag, IntEnum, IntFlag, StrEnum
from typing import Any


class Shade(Enum):
    DARK = 1


class Color(IntEnum):
    RED = 1


class Perm(Flag):
    R = 1


class Bits(IntFlag):
    B = 1


class Mode(StrEnum):
    FAST = "fast"


class Box:
    def __init__(self, v: int) -> None:
        self.v = v


def attempt(what: str, f: Any) -> None:
    try:
        print(what, f())
    except TypeError as e:
        print(what, "TypeError", e)


def check(name: str, k: Any, other: Any) -> None:
    print(name, issubclass(k, Enum), issubclass(k, IntEnum), issubclass(k, Flag), issubclass(k, int),
          issubclass(k, str), issubclass(k, object), issubclass(k, Shade), issubclass(k, Color), issubclass(k, Box))
    print(name, "tuple", issubclass(k, (int, Enum)), issubclass(k, (Box, str)), issubclass(k, (Box, float)))
    print(name, "value", issubclass(k, k), issubclass(k, other), issubclass(k, int), issubclass(k, type(1)),
          issubclass(k, type("s")))


check("Shade", Shade, Color)
check("Color", Color, Color)
check("Perm", Perm, Shade)
check("Bits", Bits, Bits)
check("Mode", Mode, Box)
b: Any = Box
print(issubclass(b, Box), issubclass(b, object), issubclass(b, Enum), issubclass(b, (Shade, Box)))
