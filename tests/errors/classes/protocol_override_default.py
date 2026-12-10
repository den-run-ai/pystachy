# error: D.f() does not implement P.f(): its parameter 'x' has another default value, and a call through the protocol that leaves 'x' out passes the protocol's default (CPython passes nothing; give both the same literal default) (making the table of C as P (for f), converted at tests/errors/classes/protocol_override_default.py:23)
from typing import Protocol


class P(Protocol):
    def f(self, x: int = 1) -> int: ...


class C:
    def f(self, x: int = 1) -> int:
        return x


class D(C):
    def f(self, x: int = 5) -> int:
        return x * 10


def make() -> C:
    return D()


p: P = make()
print(p.f())  # CPython: 50, D's own default
