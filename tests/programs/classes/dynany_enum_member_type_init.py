# pystachy: dynamic-any
# type(self) in an enum member's __init__, which runs while the module makes the class's members,
# before it binds the class as a value (its EnumType object): the class's name and module, as
# CPython gives them, rather than None (#1932). Once the module has bound it, type() of a member is
# that object, as dynany_enum_member_type.py tests
from enum import Enum, Flag
from typing import Any


class Color(Enum):
    RED = 1
    BLUE = 2

    def __init__(self, v: int) -> None:
        t = type(self)
        self.label: str = t.__name__ + str(v)
        u: Any = self
        print(t.__name__, t.__module__, type(u).__name__, self.__class__.__name__, v)


class Perm(Flag):
    R = 4
    W = 2


print(Color.RED, Color.RED.label, type(Color.BLUE).__name__, type(Color.BLUE) is Color, len(type(Color.RED)))
x: Any = Color.BLUE
print(type(x) is Color, type(x).__name__, list(type(x)), Perm.R | Perm.W, type(Perm.W) is Perm)
