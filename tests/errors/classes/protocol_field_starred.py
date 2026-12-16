# error: C does not implement P.f() here: the callable in field C.f is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method f() that calls it) (making the table of C as P (for f), converted at tests/errors/classes/protocol_field_starred.py:32)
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


def change(c: C) -> tuple[()]:
    c.f = second
    return ()


def check(p: P, c: C) -> None:
    print(p.f(*change(c)))  # CPython: 1, the callable that p.f read before change() ran


c = C()
check(c, c)
