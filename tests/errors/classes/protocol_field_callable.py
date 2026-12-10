# error: C does not implement P.f() here: its parameter 'x' has a default value, which a call that leaves it out would pass to the callable in field C.f, where CPython passes nothing and the callee takes its own default (making the table of C as P (for f), converted at tests/errors/classes/protocol_field_callable.py:18)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int = 1, /) -> int: ...


def two(x: int = 2) -> int:
    return x


class C:
    def __init__(self) -> None:
        self.f: Callable[[int], int] = two


p: P = C()
print(p.f())  # CPython: 2, the function's own default
