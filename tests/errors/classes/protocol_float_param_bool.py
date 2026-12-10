# error: expected float, got bool
from typing import Protocol


class P(Protocol):
    def f(self, x: float) -> str: ...


class C:
    def f(self, x: float) -> str:
        return repr(x)


p: P = C()
# CPython: True (C.f gets the bool)
print(p.f(True))
