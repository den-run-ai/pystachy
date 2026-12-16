# error: C does not implement P.f() here: the callable in field C.f is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method f() that calls it) (making the table of C as P (for f), converted at tests/errors/classes/protocol_field_value.py:29)
from typing import Callable, Protocol


class P(Protocol):
    def f(self) -> int: ...


def first() -> int:
    return 1


def second() -> int:
    return 2


class C:
    def __init__(self) -> None:
        self.f: Callable[[], int] = first


def check(p: P, c: C) -> None:
    saved = p.f  # CPython: reads c.f here
    c.f = second
    print(saved())  # CPython: 1


c = C()
check(c, c)
