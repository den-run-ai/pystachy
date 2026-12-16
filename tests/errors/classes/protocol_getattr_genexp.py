# error: C does not implement P.f() here: what C.__getattr__() gives for 'f' is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method f() that calls it) (making the table of C as P (for f), converted at tests/errors/classes/protocol_getattr_genexp.py:38)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int, /) -> int: ...


def first(x: int) -> int:
    return x


def nothing() -> None:
    pass


class C:
    def __init__(self) -> None:
        self.hook: Callable[[], None] = nothing

    def __getattr__(self, name: str) -> Callable[[int], int]:
        self.hook()
        return first


def outer(p: P, c: C) -> int:
    y = 1
    gen = ((y := i) for i in [100])

    def step() -> None:
        next(gen)

    c.hook = step
    return p.f(y)  # CPython: __getattr__ runs step() before y is read


c = C()
print(outer(c, c))  # CPython: 100
