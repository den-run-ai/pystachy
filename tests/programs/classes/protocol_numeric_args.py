# A protocol method's float, int or str parameter takes a value of its own type; an int, bool
# or enum member converts first (float(n), m.value), as a Callable's parameter takes it
from enum import IntEnum, StrEnum
from typing import Protocol


class Color(IntEnum):
    RED = 1


class Mode(StrEnum):
    FAST = "fast"


class P(Protocol):
    def scale(self, x: float) -> float: ...
    def count(self, n: int) -> int: ...
    def name(self, s: str) -> str: ...


class C:
    def scale(self, x: float) -> float:
        return x * 2

    def count(self, n: int) -> int:
        return n + 1

    def name(self, s: str) -> str:
        return s.upper()


class D:
    def scale(self, x: float) -> float:
        return x / 4

    def count(self, n: int) -> int:
        return n * 10

    def name(self, s: str) -> str:
        return s + "!"


ps: list[P] = [C(), D()]
for p in ps:
    n = 3
    print(p.scale(1.5), p.scale(float(n)), p.scale(x=2.0))
    print(p.count(n), p.count(Color.RED.value), p.count(n=4))
    print(p.name("a"), p.name(Mode.FAST.value), p.name(s=str(n)))
