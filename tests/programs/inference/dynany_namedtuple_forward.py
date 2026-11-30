# pystachy: dynamic-any
# A NamedTuple held in Any on the right of another object's + or * reaches that object's __add__
# or __mul__ as itself, its fields readable, as CPython passes it.
from typing import Any, NamedTuple


class N(NamedTuple):
    x: int
    y: int


class L:
    def __add__(self, o: Any) -> str:
        return "add " + type(o).__name__ + " " + str(o.x + o.y)

    def __mul__(self, o: Any) -> str:
        return "mul " + type(o).__name__ + " " + str(o.y)


a: Any = N(2, 5)
left: Any = L()
print(left + a)
print(left * a)
