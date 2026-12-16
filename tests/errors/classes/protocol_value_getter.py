# error: reading method 'f' as a value requires a known callable, got int
from typing import Protocol


class P(Protocol):
    def f(self) -> int: ...


class C:
    @property
    def f(self) -> int:
        return 0


def read(p: P) -> None:
    saved = p.f
    print(callable(saved), bool(saved))  # CPython prints False False.


read(C())
