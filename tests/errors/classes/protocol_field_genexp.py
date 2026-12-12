# error: F does not implement P.f() here: the callable in field F.f is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method f() that calls it) (making the table of F as P (for f), converted at tests/errors/classes/protocol_field_genexp.py:29)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int, /) -> int: ...


def first(x: int) -> int:
    return x


class F:
    def __init__(self) -> None:
        self.f: Callable[[int], int] = first


def outer(p: P) -> list[int]:
    y = 1
    gen = ((y := i) for i in [100, 200])
    out = [p.f(y)]
    next(gen)
    out.append(p.f(y))
    next(gen)
    out.append(p.f(y))
    return out


print(outer(F()))  # CPython: [1, 100, 200]
