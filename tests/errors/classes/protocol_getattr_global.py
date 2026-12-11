# error: D does not implement P.f() here: what D.__getattr__() gives for 'f' is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method f() that calls it) (making the table of D as P (for f), converted at tests/errors/classes/protocol_getattr_global.py:27)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int, /) -> int: ...


def first(x: int) -> int:
    return x


g = 1


class D:
    def __getattr__(self, name: str) -> Callable[[int], int]:
        global g
        g = 100
        return first


def via(p: P) -> int:
    return p.f(g)  # CPython: 100, the global that reading p.f stored before g is read


print(via(D()))
