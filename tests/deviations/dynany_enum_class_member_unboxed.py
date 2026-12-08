# pystachy: dynamic-any
# A member of an IntEnum or flag class, read through the class held as an Any value, raises
# NotImplementedError: CPython's IntEnum member is also an int, which an Any value here cannot
# hold, and a flag member's operators do not take Any operands. Read it from the class instead.
from enum import Flag, IntEnum
from typing import Any


class Color(IntEnum):
    RED = 1


class Perm(Flag):
    R = 1


def read(k: Any) -> None:
    try:
        print(k.RED if k is Color else k.R)
    except NotImplementedError as e:
        print("NotImplementedError", e)


read(Color)
read(Perm)
print(Color.RED, Perm.R)
