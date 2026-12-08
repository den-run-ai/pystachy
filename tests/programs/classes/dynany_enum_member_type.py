# pystachy: dynamic-any
# type() of an enum member, and its __class__, is its enum class as a value, the EnumType object
# that the class's name gives (#1932): typed, of a member a base class's method takes, of one that
# may be None, and of one held in Any (a flag member's: dynany_enum_member_type_flag.py)
from enum import Enum, IntEnum
from typing import Any


class Shade(Enum):
    DARK = 1
    LIGHT = 2


class Color(Enum):
    RED = 1


class Base(Enum):
    def same(self, o: "Base") -> bool:
        return type(self) is type(o)

    def kind(self) -> str:
        return type(self).__name__


class Tone(Base):
    LOW = 1
    HIGH = 2

    def other(self) -> "Tone":
        return type(self)(3 - self.value)


class Num(IntEnum):
    ONE = 1
    TWO = 2


t = type(Shade.DARK)
print(t is Shade, t == Shade, Shade is t, issubclass(t, Enum), issubclass(t, (int, Shade)), repr(t))
print(t.LIGHT, t(2), t["DARK"], list(t), len(t), Shade.LIGHT in t)
print(Shade.DARK.__class__ is Shade, type(Shade.DARK) == type(Shade.LIGHT))
print(type(Shade.DARK) == type(Color.RED), type(Shade.DARK) is not type(Color.RED))
print(type(Shade.DARK) == int, type(Shade.DARK) in (Color, Shade))
print([type(m) for m in Shade], str(type(Shade.DARK)), f"{type(Color.RED)}")

print(Tone.LOW.same(Tone.HIGH), Tone.LOW.kind(), Tone.LOW.other(), type(Tone.HIGH) is Tone)


def kind(m: Shade | None) -> Any:
    return type(m)


print(kind(Shade.DARK), kind(None))

k = type(Shade.DARK)
print(k)
k = type(5)
print(k)

x: Any = Shade.DARK
v = type(x)
print(v is Shade, v == Shade, issubclass(v, Enum), repr(v), v.LIGHT, v(1), len(v))
for a in [Shade.DARK, Color.RED, 1, "a"]:
    print(type(a), type(a).__name__)

# (an IntEnum member is not one: its class's calls give members, which cannot be Any values)
print(type(Num.ONE).__name__, type(Num.ONE) == type(Num.TWO))
