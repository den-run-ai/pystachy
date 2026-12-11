# must keep compiling: calls on the value, a class's own C.m(o), super()
from typing import Protocol


class P(Protocol):
    def value(self) -> int:
        return 10

    def twice(self, k: int = 2) -> int: ...


class C:
    def value(self) -> int:
        return 20

    def twice(self, k: int = 2) -> int:
        return self.value() * k


class D(C):
    def value(self) -> int:
        return C.value(self) + 1


def check(p: P) -> None:
    print(p.value(), p.twice(), p.twice(3), C.value(D()), D.twice(D(), k=5))


check(C())
check(D())
