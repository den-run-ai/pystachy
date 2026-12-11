# error: C does not implement P.f() here: what C.__getattr__() gives for 'f' is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method f() that calls it) (making the table of C as P (for f), converted at tests/errors/classes/protocol_getattr_method.py:28)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int, /) -> int: ...


def first(x: int) -> int:
    return 1


class C:
    def __getattr__(self, name: str) -> Callable[[int], int]:
        print("getattr", name)
        return first


def arg() -> int:
    print("arg")
    return 0


def check(p: P) -> None:
    print(p.f(arg()))  # CPython: getattr f, then arg


check(C())
