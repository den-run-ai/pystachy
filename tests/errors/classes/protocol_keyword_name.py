# error: C.f() does not implement P.f(): its parameter for 'x' is 'y', and a call through the protocol may pass 'x' by keyword (take it as 'x', not positional-only, or declare the protocol's parameter positional-only, before /) (making the table of C as P (for f), converted at tests/errors/classes/protocol_keyword_name.py:14)
from typing import Protocol


class P(Protocol):
    def f(self, x: int) -> int: ...


class C:
    def f(self, y: int) -> int:
        return y


p: P = C()
print(p.f(x=3))  # CPython: TypeError, C.f() got an unexpected keyword argument 'x'
