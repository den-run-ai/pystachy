# error: C does not implement P.f() here: the callable in field C.f is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method f() that calls it) (making the table of C as P (for f), converted at tests/errors/classes/protocol_field_lookup.py:34)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int, /) -> int: ...


def first(x: int) -> int:
    return 1


def second(x: int) -> int:
    return 2


class C:
    def __init__(self) -> None:
        self.f: Callable[[int], int] = first


def change(c: C) -> int:
    c.f = second
    return 0


def check(p: P, c: C) -> None:
    saved = p.f
    print(p.f(change(c)))  # CPython: 1, the callable that p.f read before change() ran
    print(saved(0))  # CPython: 1, read where saved was bound


c = C()
check(c, c)
