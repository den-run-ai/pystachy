# error: expected int, got Color (a member of Color is held as it is by a variable, field, parameter or return annotated int, not here: use its .value)
from enum import IntEnum
from typing import Protocol


class Color(IntEnum):
    RED = 1


class P(Protocol):
    def f(self, x: int) -> str: ...


class C:
    def f(self, x: int) -> str:
        return repr(x)


p: P = C()
# CPython: <Color.RED: 1> (C.f gets the member)
print(p.f(Color.RED))
