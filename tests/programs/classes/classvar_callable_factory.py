# One factory supplies both Python functions and a builtin. Check the
# selected function before arguments run, and raise only at the call.
from typing import Callable, ClassVar


def minus() -> int:
    return -7


def plus() -> int:
    return 7


def pick(flag: bool) -> Callable[[], int]:
    if flag:
        return minus
    return plus


def negate(n: int) -> int:
    return -n


def select(flag: bool) -> Callable[[int], int]:
    if flag:
        return negate
    return abs


def make(n: int) -> Callable[[], int]:
    def inner() -> int:
        return n

    return inner


class C:
    go: ClassVar[Callable[[], int]] = pick(True)
    captured: ClassVar[Callable[[], int]] = make(10)
    value: ClassVar[Callable[[int], int]] = select(False)
    other: ClassVar[Callable[[int], int]] = select(True)


def argument() -> int:
    print("argument")
    return 42


c = C()
print(C.go(), c.value(-7), C.other(9))
saved = c.go
try:
    print(saved())
except TypeError as exc:
    print(exc)
try:
    print(c.other(argument()))
except TypeError as exc:
    print(exc)
try:
    print(c.captured())
except TypeError as exc:
    print(exc)
