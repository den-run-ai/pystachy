# error: C.f() does not implement P.f(): its parameter 'x' has no default value, and a call through the protocol that leaves 'x' out passes the protocol's default (CPython passes nothing; give both the same literal default) (making the table of C as P (for f), converted at tests/errors/classes/protocol_default_missing.py:14)
from typing import Protocol


class P(Protocol):
    def f(self, x: int = 1) -> int: ...


class C:
    def f(self, x: int) -> int:
        return x


p: P = C()
print(p.f())  # CPython: TypeError, C.f() missing 1 required positional argument: 'x'
