# pystachy: dynamic-any
# An Any value of a class that a function's body defines: errors name it by its __name__ (L), as
# CPython's do; __qualname__ and repr() keep make.<locals>.L
from typing import Any


def read(a: Any) -> None:
    try:
        print(a.zz)
    except AttributeError as ex:
        print(ex)
    print(type(a).__name__, type(a).__qualname__, type(a))
    print(repr(a).split(" object at ")[0])


def make() -> None:
    class L:
        def __init__(self) -> None:
            self.n = 1

    read(L())


make()
