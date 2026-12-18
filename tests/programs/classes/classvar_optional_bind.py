# A function in a ClassVar whose type is optional (Callable | None) binds to the object it is
# read through once narrowed, as a non-optional one does: CPython passes the object, so a
# function taking one argument raises TypeError and one whose first parameter takes the object
# gets it, and the argument as its second (#2120).
from typing import Callable, ClassVar, Optional


def neg(x: int) -> int:
    return -x


def keep(x: object, y: int = 8) -> int:
    return y


def arg(x: int) -> int:
    print("arg", x)
    return x


class A:
    g: ClassVar[Callable[[int], int] | None] = None


class B:
    g: ClassVar[Optional[Callable[[int], int]]] = keep


def run(f: Callable[[int], int] | None) -> None:
    if f is None:
        print("None")
        return
    try:
        print(f(arg(5)))
    except TypeError as e:
        print("TypeError", e)


run(A().g)
run(B().g)
A.g = neg
run(A().g)
a = A()
if a.g is not None:
    try:
        print(a.g(arg(6)))
    except TypeError as e:
        print("TypeError", e)
print(A.g(3) if A.g is not None else 0, B.g(4) if B.g is not None else 0)
A.g = keep
B.g = None
run(A().g)
run(B().g)
