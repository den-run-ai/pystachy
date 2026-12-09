# type() of an enum class is CPython's EnumType, the class of every enum class, and EnumType
# (EnumMeta) read as a value is that class object too, in a module that keeps Any static (#1981):
# printed, compared, hashed, held by containers and functions and tested by issubclass()
from enum import Enum, EnumMeta, EnumType, Flag, IntFlag, auto


class Color(Enum):
    RED = 1
    GREEN = 2


class Perm(Flag):
    R = auto()
    W = auto()


class IP(IntFlag):
    A = 1


def name_of(c: type) -> str:
    return c.__name__


def pick(flag: bool) -> type:
    return type(Color) if flag else int


print(type(Color), str(type(Perm)), repr(type(IP)))
print(f"{type(Color)} {type(Perm)!r} {EnumType} {EnumMeta!s}")
print(issubclass(type(Color), type), issubclass(type(Perm), EnumType), issubclass(type(IP), EnumMeta))
print(issubclass(type(Color), int), issubclass(int, EnumType), issubclass(EnumType, type), issubclass(EnumType, object))
print(issubclass(type(Color), (int, type)), issubclass(type(Perm), (int, str)))
t = type(Color)
print(t is type(Perm), t == type(IP), t != type(Perm), t is EnumType, EnumMeta is EnumType)
print(isinstance(type(Color), type), isinstance(Color, type(Perm)), isinstance(Color.RED, type(Color)))
print(type(type(Color)), type(EnumType))
d = {type(Color): "meta", int: "int"}
print(d[type(Perm)], d[EnumType], type(IP) in d, hash(type(Color)) == hash(EnumType))
ts: list[type] = [type(Color), int, EnumType]
print(ts[0] is ts[2], ts[1] is ts[0], len(ts))
print(type(Color).__name__, type(Color).__qualname__, type(Color).__module__)
print(name_of(type(Color)), name_of(EnumType), name_of(int))
print(pick(True), pick(False), pick(True) is EnumType)
x = Color if len("ab") == 2 else None
y = Color if len("ab") == 3 else None
print(type(x), type(y))
