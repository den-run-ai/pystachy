# error: C does not implement P.__add__() on its class: an operator cannot use a field or __getattr__ (call the method explicitly)
from typing import Callable, Protocol


class P(Protocol):
    def __add__(self, other: int) -> int: ...


def add(i: int) -> int:
    return i + 1


class C:
    def __getattr__(self, name: str) -> Callable[[int], int]:
        print("lookup", name)
        return add


def check(p: P) -> None:
    print(p + 1)  # CPython raises TypeError without consulting __getattr__


check(C())
