# error: G does not implement P.f() here: its parameter 'x' has a default value, which a call that leaves it out would pass to what G.__getattr__() gives for 'f', where CPython passes nothing and the callee takes its own default (making the table of G as P (for f), converted at tests/errors/classes/protocol_getattr_default.py:22)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int = 1, /) -> int: ...


def ident(x: int = 2, /) -> int:
    return x


class G:
    def __getattr__(self, name: str) -> Callable[[int], int]:
        return ident


def run(p: P) -> int:
    return p.f()  # CPython: 2, ident's own default


print(run(G()))
