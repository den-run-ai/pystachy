# pystachy: dynamic-any
# An Any value of a class that a function's body defines: errors name it by its __name__ (L), as
# CPython's do
from typing import Any


def read(a: Any) -> None:
    try:
        print(a.zz)
    except AttributeError as ex:
        print(ex)
    print(type(a).__name__)


def make() -> None:
    class L:
        def __init__(self) -> None:
            self.n = 1

    read(L())


make()
