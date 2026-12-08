# pystachy: dynamic-any
# An IntEnum or StrEnum class held as an Any value, called or subscripted, raises
# NotImplementedError: CPython's IntEnum member is also an int, a StrEnum's a str, which an Any
# value here cannot hold (#1940). The program's other calls and subscripts of Any values compile.
# C.__members__ read through an Any value raises NotImplementedError too, where CPython gives a
# mappingproxy, also through getattr() with a default. Use the class itself instead.
from enum import Enum, Flag, IntEnum, StrEnum
from typing import Any


class Num(IntEnum):
    ONE = 1
    TWO = 2


class Word(StrEnum):
    A = "a"


class Color(Enum):
    RED = 1


class Perm(Flag):
    R = 1


def attempt(what: str, k: Any) -> None:
    try:
        if what == "call":
            print(k(2) if k is Num else k("a"))
        elif what == "index":
            print(k["ONE"] if k is Num else k["A"])
        elif what == "members":
            print(len(k.__members__))
        else:
            print(getattr(k, "__members__", None) is None)
    except NotImplementedError as e:
        print("NotImplementedError", e)


attempt("call", Num)
attempt("call", Word)
attempt("index", Num)
attempt("members", Num)
attempt("members", Color)
attempt("members", Perm)
attempt("getattr", Color)
t: Any = type(Num.ONE)
try:
    print(t(9))
except ValueError as e:
    print("ValueError", e)
print(Num(2), Num["ONE"], Word("a"), len(Num.__members__), len(Color.__members__))
