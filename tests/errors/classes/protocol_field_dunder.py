# error: C does not implement P.__getitem__() here: the callable in field C.__getitem__ is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method __getitem__() that calls it) (making the table of C as P (for __getitem__), converted at tests/errors/classes/protocol_field_dunder.py:32)
from typing import Callable, Protocol


class P(Protocol):
    def __getitem__(self, i: int, /) -> int: ...


def first(i: int) -> int:
    return 1


def second(i: int) -> int:
    return 2


class C:
    def __init__(self) -> None:
        self.__getitem__: Callable[[int], int] = first


def change(c: C) -> int:
    c.__getitem__ = second
    return 0


def check(p: P, c: C) -> None:
    print(p.__getitem__(change(c)))  # CPython: 1, the callable read before change() ran


c = C()
check(c, c)
