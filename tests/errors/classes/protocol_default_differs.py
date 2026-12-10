# error: C.f() does not implement P.f(): its parameter 'x' has another default value, and a call through the protocol that leaves 'x' out passes the protocol's default (CPython passes nothing; give both the same literal default) (making the table of C as P (for f), converted at tests/errors/classes/protocol_default_differs.py:18)
from typing import Protocol


class P(Protocol):
    def f(self, x: int = 1) -> int: ...


class C:
    def f(self, x: int = 2) -> int:
        return x


def use(p: P) -> int:
    return p.f()  # CPython: 2, C's own default


print(use(C()))
