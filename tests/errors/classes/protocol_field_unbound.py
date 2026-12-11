# error: C does not implement P.f() here: the callable in field C.f is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method f() that calls it) (making the table of C as P (for f), converted at tests/errors/classes/protocol_field_unbound.py:32)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int, /) -> int: ...


def first(x: int) -> int:
    return x + 1


class C:
    f: Callable[[int], int]

    def __init__(self, set: bool) -> None:
        if set:
            self.f = first


def check(p: P, flag: bool) -> None:
    if flag:
        x = 1
    try:
        print(p.f(x))
    except AttributeError:
        print("no f")  # CPython: reading p.f fails before x is read
    except UnboundLocalError:
        print("no x")


check(C(True), True)
check(C(False), False)
