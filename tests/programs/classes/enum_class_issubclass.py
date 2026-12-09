# issubclass() of an enum class with members on either side, against enum, builtin, exception and
# ordinary classes, named directly, qualified, aliased or in tuples, as CPython's enum classes
# derive from their bases (an enum class of int and Enum from neither IntEnum nor ReprEnum).
import enum
from enum import Enum, Flag, IntEnum, IntFlag, StrEnum
from enum import Enum as E


class Color(Enum):
    RED = 1


class Num(IntEnum):
    ONE = 1


class Name(StrEnum):
    A = "a"


class Perm(Flag):
    R = 1


class Bits(IntFlag):
    X = 1


class Mixed(int, Enum):
    M = 1


class Plain:
    pass


print("enum", issubclass(Color, Enum), issubclass(Num, Enum), issubclass(Num, IntEnum), issubclass(Perm, Flag),
      issubclass(Bits, Flag), issubclass(Bits, IntFlag), issubclass(Name, StrEnum), issubclass(Color, Flag))
print("builtin", issubclass(Num, int), issubclass(Name, str), issubclass(Bits, int), issubclass(Mixed, int),
      issubclass(Color, int), issubclass(Perm, int), issubclass(Name, int), issubclass(Color, object),
      issubclass(Color, type))
print("mixin", issubclass(Mixed, Enum), issubclass(Mixed, IntEnum), issubclass(Mixed, enum.ReprEnum))
print("self", issubclass(Color, Color), issubclass(Num, Color), issubclass(Name, Num))
print("names", issubclass(Color, enum.Enum), issubclass(Color, E), issubclass(Num, enum.IntFlag))
print("tuple", issubclass(Color, (int, Enum)), issubclass(Name, (int, str)), issubclass(Mixed, (str, enum.IntEnum)),
      issubclass(Num, (Plain, Color)), issubclass(Color, ()))
print("second", issubclass(bool, Color), issubclass(int, Num), issubclass(str, Name), issubclass(Plain, Color),
      issubclass(bool, (Color, int)), issubclass(int, (Name, Mixed)), issubclass(Plain, (Name, Plain)))
print("ordinary", issubclass(Color, Plain), issubclass(Num, (Plain, float)))
print("exception", issubclass(Color, Exception), issubclass(Num, (ValueError, KeyError)))


def local() -> None:
    k = Num
    print("local", issubclass(k, int), issubclass(k, Color), issubclass(bool, k), issubclass(k, (str, k)))


def objects(c: type[Plain]) -> None:
    k = Color
    print("objects", issubclass(c, k), issubclass(c, (k, Plain)), issubclass(c, (Num, k)))


local()
objects(Plain)
