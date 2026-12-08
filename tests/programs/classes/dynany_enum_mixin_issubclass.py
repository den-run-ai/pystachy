# pystachy: dynamic-any
# issubclass() of an enum class held in Any (its EnumType object) where the compiler derives the
# class from more classes than CPython's does: an enum class of int or str and Enum derives from
# int or str and Enum only, not IntEnum, StrEnum or ReprEnum. And the enum classes without members
# that an enum class derives from, Enum's and IntEnum's among them, as Any values themselves
from enum import Enum, Flag, IntEnum, IntFlag, ReprEnum, StrEnum
from typing import Any


class C(int, Enum):
    A = 1


class S(str, Enum):
    B = "b"


class N(IntEnum):
    X = 1


class Base(Enum):
    def kind(self) -> str:
        return "base"


class Tone(Base):
    LOW = 1


class Perm(Flag):
    R = 4


k: Any = C
s: Any = S
n: Any = N
print(issubclass(k, IntEnum), issubclass(k, int), issubclass(k, Enum))
print(issubclass(s, StrEnum), issubclass(s, str), issubclass(s, Enum))
print(issubclass(k, ReprEnum), issubclass(k, IntFlag), issubclass(s, ReprEnum), issubclass(k, str))
print(issubclass(k, (IntEnum, StrEnum)), issubclass(k, (IntEnum, int)), issubclass(s, (StrEnum, ReprEnum)))
print(issubclass(n, IntEnum), issubclass(n, ReprEnum), issubclass(n, int), issubclass(n, Enum))
for t in [IntEnum, ReprEnum, StrEnum, Enum, Flag, IntFlag, int, str, object]:
    v: Any = t
    print(t.__name__, issubclass(k, v), issubclass(s, v), issubclass(n, v))
a: Any = Tone
p: Any = Perm
for t in [Enum, Flag, IntEnum]:
    w: Any = t
    print(t.__name__, issubclass(a, w), issubclass(p, w), issubclass(a, (int, w)))
print(issubclass(a, Base), issubclass(a, (int, Base)), issubclass(p, Base), issubclass(k, C), issubclass(k, S))
