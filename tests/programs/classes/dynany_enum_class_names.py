# pystachy: dynamic-any
# An enum class held as an Any value (its EnumType object) answers __name__, __qualname__ and
# __module__ as the class does, and isinstance(k, type), also where a typed value holds it.
from enum import Enum, Flag, IntEnum
from typing import Any
import enum_palette


class Shade(Enum):
    DARK = 1


class Color(IntEnum):
    RED = 1


class Perm(Flag):
    R = 1


class Outer:
    class Inner(Enum):
        A = 1


class Holder:
    def __init__(self) -> None:
        self.kind = Shade


def names(k: Any) -> None:
    print(k.__name__, k.__qualname__, k.__module__, isinstance(k, type), isinstance(k, (int, type)),
          isinstance(k, Enum), isinstance(k, object))


names(Shade)
names(Color)
names(Perm)
names(Outer.Inner)
names(enum_palette.Color)
names(enum_palette.Weight)
names(int)
h = Holder()
print(h.kind.__name__, h.kind.__qualname__, h.kind.__module__, isinstance(h.kind, type))
print(isinstance(Shade, type), isinstance(Perm, type), isinstance(Shade.DARK, type))
