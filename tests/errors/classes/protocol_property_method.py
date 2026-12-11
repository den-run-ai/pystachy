# error: C does not implement P.f() here: C.f is a property, which is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method f() that calls its value) (making the table of C as P (for f), converted at tests/errors/classes/protocol_property_method.py:26)
from typing import Callable, Protocol


class P(Protocol):
    def f(self) -> int: ...


def one() -> int:
    return 1


class C:
    @property
    def f(self) -> Callable[[], int]:
        print("getter")
        return one


def check(p: P) -> None:
    saved = p.f  # CPython: the getter runs here
    print("saved")
    print(saved())


check(C())
