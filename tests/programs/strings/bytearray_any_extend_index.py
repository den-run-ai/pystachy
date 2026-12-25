# pystachy: dynamic-any
# bytearray.extend() of an Any iterable takes each item by the index protocol, as CPython's
# _getbytevalue() does: the __index__() of the item's class (an instance attribute of that name
# is not one), a bool result as its int, another result CPython's TypeError, and a result
# outside range(0, 256) its ValueError. The bytearray keeps its bytes when an item fails.
import warnings
from typing import Any

warnings.simplefilter("ignore", DeprecationWarning)  # (CPython's, for a bool from __index__)


def index() -> int:
    return 65


class Inst:
    def __init__(self) -> None:
        self.__index__ = index


class BoolIdx:
    def __index__(self) -> bool:
        return True


class StrIdx:
    def __index__(self) -> str:
        return "x"


class Big:
    def __index__(self) -> int:
        return 300


class Plain:
    pass


def items(xs: list[Any]) -> Any:
    return xs


cases: list[list[Any]] = [[Inst()], [BoolIdx()], [StrIdx()], [Big()], [Plain()], [66, BoolIdx(), 67], [68, False, True]]
for xs in cases:
    b = bytearray(b"ab")
    try:
        b.extend(items(xs))
        print(b)
    except (TypeError, ValueError) as e:
        print(type(e).__name__, e, b)
