# A class attribute whose type is an optional Callable (not a ClassVar), whose default is a
# function, binds that function to an object that keeps the default, as a Callable's does, while
# another object's own assignment stays unbound; None stays None (#2120).
from typing import Callable


def neg(x: int) -> int:
    return -x


def keep(x: object, y: int = 8) -> int:
    return y


class E:
    g: Callable[[int], int] | None = keep


class N:
    g: Callable[[int], int] | None = None


a = E()
b = E()
b.g = neg
print(a.g(5) if a.g is not None else 0, b.g(5) if b.g is not None else 0)
n = N()
print(n.g is None)
n.g = neg
print(n.g(2) if n.g is not None else 0)
