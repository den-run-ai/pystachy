# error: expected float, got int (write a float literal like 1.0, or use float())
from typing import Protocol


class P(Protocol):
    def f(self, x: float) -> str: ...


class C:
    def f(self, x: float) -> str:
        return repr(x)


p: P = C()
print(p.f(x=2.5))
# CPython: 2 (the int passed by name)
print(p.f(x=2))
