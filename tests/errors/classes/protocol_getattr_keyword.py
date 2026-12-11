# error: G does not implement P.f() here: its parameter 'x' may be passed by keyword, which what G.__getattr__() gives for 'f' may not take by that name (declare the protocol's parameters positional-only, before /) (making the table of G as P (for f), converted at tests/errors/classes/protocol_getattr_keyword.py:26)
from typing import Callable, Protocol


class P(Protocol):
    def f(self, x: int) -> int: ...


def ident(y: int, /) -> int:
    return y


class G:
    def __getattr__(self, name: str) -> Callable[[int], int]:
        return ident


def run(p: P) -> int:
    try:
        return p.f(x=1)
    except TypeError:
        print("TypeError")  # CPython: ident takes no keyword x
        return -1


print(run(G()))
