# error: reading method 'f' as a value requires a known callable, got Callable[[], int] | None
from typing import Callable, Protocol


class P(Protocol):
    def f(self) -> int: ...


class C:
    @property
    def f(self) -> Callable[[], int] | None:
        return None


def read(p: P) -> None:
    saved = p.f
    print(saved is None)


read(C())
