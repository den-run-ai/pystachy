# error: calling a class object that may be any class's (type[object]) is not supported
# type() of an enum class is EnumType's class object, which makes no enum class here (#1981)
from enum import Enum


class Color(Enum):
    RED = 1


k = type(Color)
print(k("Shade", ["DARK"]))
