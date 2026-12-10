# error: C.f() does not implement P.f(): its parameter for 'x' is positional-only, and a call through the protocol may pass 'x' by keyword (take it as 'x', not positional-only, or declare the protocol's parameter positional-only, before /) (making the table of C as P (for f), converted at tests/errors/classes/protocol_positional_only.py:14)
from typing import Protocol


class P(Protocol):
    def f(self, x: int) -> int: ...


class C:
    def f(self, x: int, /) -> int:
        return x


p: P = C()
print(p.f(x=3))  # CPython: TypeError, C.f() got some positional-only arguments passed as keyword arguments: 'x'
