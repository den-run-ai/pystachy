# pystachy: dynamic-any
# An IntEnum or StrEnum class held as an Any value, called or subscripted, raises
# NotImplementedError: CPython's IntEnum member is also an int, a StrEnum's a str, which an Any
# value here cannot hold (#1940). The program's other calls and subscripts of Any values compile.
# C.__members__ read through an Any value is C's mappingproxy, as in CPython
# (tests/programs/classes/dynany_enum_members_any.py).
from enum import Enum, IntEnum, StrEnum
from typing import Any


class Num(IntEnum):
    ONE = 1
    TWO = 2


class Word(StrEnum):
    A = "a"


class Color(Enum):
    RED = 1


def attempt(what: str, k: Any) -> None:
    try:
        if what == "call":
            print(k(2) if k is Num else k("a"))
        else:
            print(k["ONE"] if k is Num else k["A"])
    except NotImplementedError as e:
        print("NotImplementedError", e)


attempt("call", Num)
attempt("call", Word)
attempt("index", Num)
t: Any = type(Num.ONE)
try:
    print(t(9))
except ValueError as e:
    print("ValueError", e)
print(Num(2), Num["ONE"], Word("a"), len(Num.__members__), len(Color.__members__))
