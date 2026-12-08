# pystachy: dynamic-any
# isinstance() of an Any value and a class held as a value in a program with enum classes: an enum
# class held as an Any value is a class of the type CPython's EnumType is, which derives from type,
# and its members are instances of it and of the classes it derives from
from enum import Enum, Flag
from typing import Any

log: list[str] = []


class P:
    pass


class Color(Enum):
    RED = 1


class Perm(Flag):
    R = 1
    W = 2


def f(v: Any) -> Any:
    log.append(f"f {type(v).__name__}")
    return v


def main() -> None:
    xs: list[Any] = [Color.RED, Perm.R, Perm.R | Perm.W, Color, Perm, P(), P, 1, None]
    ks: list[Any] = [Color, Perm, Enum, Flag, P, type, object, int, type(Color), type(Perm)]
    for x in xs:
        print("".join("T" if isinstance(x, k) else "." for k in ks), isinstance(x, type(x)))
    for x in xs:
        print([issubclass(type(x), k) for k in ks[5:]])
    c: Any = Color
    print(isinstance(c, type), issubclass(type(c), type), issubclass(type(Color), type), issubclass(type(Perm), type), isinstance(Perm, type))
    for bad in [5, None, Color.RED]:
        log.clear()
        try:
            print(isinstance(f(xs[0]), f(bad)))
        except TypeError as e:
            print("TypeError", e, log)


main()
