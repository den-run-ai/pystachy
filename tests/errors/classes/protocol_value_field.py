# error: reading method 'f' as a value requires a known callable, got int
from typing import Protocol


class P(Protocol):
    def f(self) -> int: ...


class C:
    def __init__(self) -> None:
        self.f: int = 0


def read(p: P) -> None:
    print(callable(p.f))


read(C())
