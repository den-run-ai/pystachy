# A class-level callable that cannot be a Python function is read through an
# object unbound, as CPython reads a builtin or a bound method. An object that
# assigns its own value in __init__ never reads the class's default.
import sys
from typing import Callable, ClassVar


def builtin_len() -> Callable[[str], int]:
    return len


class Counter:
    def __init__(self, n: int) -> None:
        self.n = n

    def get(self) -> int:
        return self.n


counter = Counter(4)


def make() -> Callable[[], int]:
    def inner() -> int:
        return 5

    return inner


def minus() -> int:
    return -7


class C:
    size: ClassVar[Callable[[str], int]] = builtin_len()
    bound: ClassVar[Callable[[], int]] = counter.get
    fresh: ClassVar[Callable[[], int]] = Counter(6).get


class D:
    go: Callable[[], int] = make()

    def __init__(self, f: Callable[[], int]) -> None:
        self.go = f


c = C()
print(c.size("abc"), c.bound(), c.fresh())
C.bound = Counter(9).get if len(sys.argv) > 0 else counter.get
C.size = builtin_len()
print(c.bound(), c.size("ab"))
print(D(minus).go(), D(make()).go())
