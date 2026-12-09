# type() of a Flag or IntFlag class is CPython's EnumType, the class of every enum class, and
# isinstance() of the class and EnumType is True (#1974), in a module that keeps Any static
from enum import Enum, Flag, IntFlag, EnumType


class Color(Enum):
    RED = 1


class Perm(Flag):
    R = 1


class IP(IntFlag):
    X = 1


print(isinstance(Perm, EnumType), isinstance(IP, EnumType), isinstance(Color, EnumType))
print(type(Perm).__name__, type(Perm) is EnumType, type(IP) is type(Color))
