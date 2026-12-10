# error: expected float, got int (write a float literal like 1.0, or use float())
from typing import Protocol


class P(Protocol):
    def f(self, x: float) -> float: ...


class C:
    def f(self, x: float) -> float:
        return x * 2


p: P = C()
# CPython: 2 (C.f gets the int); the table's entry takes the parameter's float, where a
# direct call of C.f compiles it for the int
print(p.f(1))
